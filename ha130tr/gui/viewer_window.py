"""HA-130TR 데이터 뷰어 / 구간 분석 창.

    python data_viewer.py                 # 기본: 프로그램 옆 data 폴더 (마지막으로 본 폴더)
    python data_viewer.py D:\\logs         # 다른 폴더
    python data_viewer.py 파일.csv         # 파일을 열어서 시작

- 왼쪽: 폴더의 CSV 목록 (최신 파일이 위, 클릭하면 열림, 새 파일이 생기면 목록이 저절로 바뀜)
- 가운데: Torque / RPM 그래프. 왼쪽 버튼 끌기 = 구간 선택, 휠 = 시간축 확대/축소, 오른쪽 버튼 끌기 = 이동
- 오른쪽: 선택 구간(없으면 파일 전체)의 분석 결과, 복사, 선택 구간 CSV 저장
"""

from __future__ import annotations

import argparse
import csv
import logging
import threading
from datetime import datetime
from pathlib import Path

import pyqtgraph as pg
from PySide6.QtCore import QFileSystemWatcher, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import DEFAULT_DATA_DIR, __version__
from ..i18n import LANGUAGES, get_language, set_language, tr
from ..logdata import LogData, analyze, fmt_num, result_text, stat_keys
from .app import app_settings, create_app, install_excepthook, setup_logging
from .widgets import (
    LEFT_AXIS_WIDTH,
    MUTED,
    SERIES_COLORS,
    ElidedLabel,
    LanguageBox,
    bold_label,
    muted_label,
    open_folder,
    show_message,
)

log = logging.getLogger("ha130tr.viewer")
pg.setConfigOptions(antialias=False, background="w", foreground="k")

SELECT_COLOR = (42, 120, 214)


# ---------------------------------------------------------------------------
# 그래프


class SelectViewBox(pg.ViewBox):
    """왼쪽 버튼 끌기 = 구간 선택, 오른쪽/가운데 버튼 끌기 = 시간축 이동, 휠 = 시간축 확대/축소."""

    sigSelect = Signal(float, float, bool)  # x0, x1, 끌기를 마쳤는지

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.setMouseEnabled(x=True, y=False)
        self.setMenuEnabled(False)

    def mouseDragEvent(self, ev, axis=None):
        if axis is not None:
            super().mouseDragEvent(ev, axis)
            return
        btn = ev.button()
        if btn == Qt.LeftButton:
            ev.accept()
            a = self.mapSceneToView(ev.buttonDownScenePos()).x()
            b = self.mapSceneToView(ev.scenePos()).x()
            self.sigSelect.emit(min(a, b), max(a, b), ev.isFinish())
        elif btn in (Qt.RightButton, Qt.MiddleButton):
            ev.accept()
            a = self.mapSceneToView(ev.lastScenePos()).x()
            b = self.mapSceneToView(ev.scenePos()).x()
            self.translateBy(x=a - b)
            self.sigRangeChangedManually.emit(self.state["mouseEnabled"])
        else:
            ev.ignore()


class SeriesPlot(QWidget):
    """제목 + 커서 값 + 그래프 하나 (시리즈 하나)."""

    def __init__(self, name: str, color: str, parent=None):
        super().__init__(parent)
        self.name = name
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(1)
        head = QHBoxLayout()
        head.setContentsMargins(LEFT_AXIS_WIDTH, 0, 4, 0)
        self.title = QLabel(name)
        self.title.setStyleSheet(f"font-weight:bold;color:{color}")
        head.addWidget(self.title)
        head.addStretch(1)
        self.cursor_label = muted_label("")
        head.addWidget(self.cursor_label)
        lay.addLayout(head)

        self.vb = SelectViewBox()
        self.pw = pg.PlotWidget(viewBox=self.vb)
        self.pw.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.pw.setMinimumHeight(120)
        self.pw.setAcceptDrops(False)  # 파일 끌어다 놓기는 창이 받는다
        p = self.pw.getPlotItem()
        p.showGrid(x=True, y=True, alpha=0.25)
        p.getAxis("left").enableAutoSIPrefix(False)
        p.getAxis("bottom").enableAutoSIPrefix(False)
        p.getAxis("left").setWidth(LEFT_AXIS_WIDTH)
        p.setClipToView(True)
        p.setDownsampling(auto=True, mode="peak")  # 점이 많으면 구간별 최소/최대로 줄여 그림 (피크가 사라지지 않음)
        p.setMenuEnabled(False)
        p.hideButtons()
        self.vb.setAutoVisible(y=True)  # 세로축은 보이는 구간의 데이터에 맞춤
        self.plot = p
        self.curve = p.plot(pen=pg.mkPen(color, width=1.3))
        self.region = pg.LinearRegionItem(
            orientation="vertical",
            movable=True,
            brush=pg.mkBrush(*SELECT_COLOR, 40),
            hoverBrush=pg.mkBrush(*SELECT_COLOR, 60),
            pen=pg.mkPen(SELECT_COLOR, width=1),
        )
        self.region.setZValue(10)
        self.region.hide()
        p.addItem(self.region, ignoreBounds=True)
        self.cursor = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen("#757575", width=1, style=Qt.DotLine))
        self.cursor.hide()
        p.addItem(self.cursor, ignoreBounds=True)
        lay.addWidget(self.pw, 1)


# ---------------------------------------------------------------------------
# 왼쪽: 파일 목록


def _size_text(size: int) -> str:
    return f"{size / 1024:,.0f} KB" if size < 1024**2 else f"{size / 1024**2:,.1f} MB"


class FilePanel(QWidget):
    fileChosen = Signal(str)
    folderChanged = Signal(str)

    def __init__(self, folder: Path, parent=None):
        super().__init__(parent)
        self.folder = Path(folder)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.addWidget(bold_label(tr("로그 파일")))
        self.folder_label = ElidedLabel("")
        self.folder_label.setStyleSheet(f"color:{MUTED}")
        lay.addWidget(self.folder_label)
        row = QHBoxLayout()
        self.btn_refresh = QPushButton(tr("새로고침"))
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_folder = QPushButton(tr("폴더 변경…"))
        self.btn_folder.clicked.connect(self._change_folder)
        self.btn_open = QPushButton(tr("폴더 열기"))
        self.btn_open.clicked.connect(lambda: open_folder(self.folder))
        for b in (self.btn_refresh, self.btn_folder, self.btn_open):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([tr("파일"), tr("크기"), tr("수정 시각")])
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        h = self.tree.header()
        h.setStretchLastSection(False)
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tree.currentItemChanged.connect(self._current_changed)
        lay.addWidget(self.tree, 1)
        self.count_label = muted_label("")
        lay.addWidget(self.count_label)

        # 로거가 새 파일을 만들면 목록을 저절로 새로 고침 (잠깐 모았다가 한 번)
        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(lambda _p: self._refresh_timer.start())
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(600)
        self._refresh_timer.timeout.connect(self.refresh)
        self.set_folder(self.folder)

    def set_folder(self, folder: Path) -> None:
        self.folder = Path(folder)
        if self._watcher.directories():
            self._watcher.removePaths(self._watcher.directories())
        if self.folder.is_dir():
            self._watcher.addPath(str(self.folder))
        self.refresh()
        self.folderChanged.emit(str(self.folder))

    def _change_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, tr("CSV 폴더 선택"), str(self.folder))
        if d:
            self.set_folder(Path(d))

    def current_path(self) -> str | None:
        it = self.tree.currentItem()
        return it.data(0, Qt.UserRole) if it is not None else None

    def refresh(self) -> None:
        """목록을 다시 읽는다 (고른 파일은 그대로, 파일을 다시 열지는 않음)."""
        self.folder_label.set_full_text(str(self.folder))
        keep = self.current_path()
        self.tree.blockSignals(True)
        self.tree.clear()
        if not self.folder.is_dir():
            self.count_label.setText(tr("폴더가 없습니다: {path}", path=self.folder))
            self.tree.blockSignals(False)
            return
        items = []
        for p in self.folder.glob("*.csv"):
            try:
                items.append((p, p.stat()))
            except OSError:
                continue
        items.sort(key=lambda x: x[1].st_mtime, reverse=True)
        for p, stt in items:
            it = QTreeWidgetItem([p.name, _size_text(stt.st_size), datetime.fromtimestamp(stt.st_mtime).strftime("%m-%d %H:%M")])
            it.setData(0, Qt.UserRole, str(p))
            it.setToolTip(0, str(p))
            it.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
            self.tree.addTopLevelItem(it)
            if keep is not None and str(p) == keep:
                self.tree.setCurrentItem(it)
        self.tree.blockSignals(False)
        self.count_label.setText(tr("{n}개 파일", n=len(items)))

    def select_path(self, path: str) -> None:
        """목록에서 그 파일을 골라 둔다 (열기 신호는 보내지 않음)."""
        self.tree.blockSignals(True)
        for i in range(self.tree.topLevelItemCount()):
            it = self.tree.topLevelItem(i)
            if Path(it.data(0, Qt.UserRole)) == Path(path):
                self.tree.setCurrentItem(it)
                self.tree.scrollToItem(it)
                break
        else:
            self.tree.clearSelection()
        self.tree.blockSignals(False)

    def _current_changed(self, cur, _prev) -> None:
        if cur is not None:
            self.fileChosen.emit(cur.data(0, Qt.UserRole))


# ---------------------------------------------------------------------------
# 오른쪽: 구간 분석


def _table(cols: int) -> QTableWidget:
    t = QTableWidget(0, cols)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    t.horizontalHeader().setStretchLastSection(True)
    return t


def _fit_height(t: QTableWidget) -> None:
    """스크롤 없이 모든 행이 보이는 높이로."""
    t.resizeRowsToContents()
    h = t.horizontalHeader().height() + t.verticalHeader().length() + 2 * t.frameWidth() + 2
    t.setFixedHeight(h)


class AnalysisPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.addWidget(bold_label(tr("구간 분석")))
        self.range_label = muted_label(tr("파일을 열면 전체 구간이 분석됩니다."), wrap=True)
        lay.addWidget(self.range_label)
        self.general = _table(2)
        self.general.setHorizontalHeaderLabels([tr("항목"), tr("값")])
        _fit_height(self.general)
        lay.addWidget(self.general)
        self.stats = _table(1)
        self.stats.setHorizontalHeaderLabels([tr("통계")])
        _fit_height(self.stats)
        lay.addWidget(self.stats)

        self.btn_zoom = QPushButton(tr("선택 구간 확대"))
        self.btn_zoom.setToolTip(tr("선택 구간에 가로축을 맞춥니다 (세로축은 보이는 데이터에 저절로 맞춰짐)."))
        lay.addWidget(self.btn_zoom)
        row = QHBoxLayout()
        self.btn_full = QPushButton(tr("전체 보기"))
        self.btn_back = QPushButton(tr("이전 보기"))
        self.btn_back.setToolTip(tr("[선택 구간 확대] / [전체 보기] 를 누르기 전의 보기로 돌아갑니다."))
        row.addWidget(self.btn_full)
        row.addWidget(self.btn_back)
        lay.addLayout(row)
        row = QHBoxLayout()
        self.btn_clear = QPushButton(tr("선택 해제"))
        self.btn_restore = QPushButton(tr("이전 선택"))
        self.btn_restore.setToolTip(tr("마지막으로 해제한 선택 구간을 되살립니다."))
        row.addWidget(self.btn_clear)
        row.addWidget(self.btn_restore)
        lay.addLayout(row)
        self.btn_copy = QPushButton(tr("분석 결과 복사 (Excel 붙여넣기)"))
        lay.addWidget(self.btn_copy)
        self.btn_export = QPushButton(tr("선택 구간 CSV로 저장…"))
        self.btn_export.setToolTip(tr("선택 구간(없으면 파일 전체)을 원본과 같은 형식의 CSV 로 저장합니다."))
        lay.addWidget(self.btn_export)
        self.help = muted_label(
            tr(
                "• 그래프를 왼쪽 버튼으로 좌우로 끌기 → 구간 선택\n"
                "• 선택 영역의 가장자리나 가운데를 끌어 조정\n"
                "• 마우스 휠 = 시간축 확대/축소\n"
                "• 오른쪽 버튼 끌기 = 시간축 이동"
            ),
            wrap=True,
        )
        lay.addWidget(self.help)
        lay.addStretch(1)

    def show_result(self, general, stats, whole: bool) -> None:
        self.range_label.setText(tr("분석 범위: 전체 파일") if whole else tr("분석 범위: 선택 구간 (그래프의 파란 영역)"))
        g = self.general
        g.setRowCount(len(general))
        for r, (k, v) in enumerate(general):
            g.setItem(r, 0, QTableWidgetItem(k))
            it = QTableWidgetItem(v)
            it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            g.setItem(r, 1, it)
        g.resizeColumnToContents(0)
        _fit_height(g)

        names = list(stats)
        keys = stat_keys(stats)
        s = self.stats
        s.setColumnCount(1 + len(names))
        s.setHorizontalHeaderLabels([tr("통계")] + names)
        s.setRowCount(len(keys))
        for r, key in enumerate(keys):
            s.setItem(r, 0, QTableWidgetItem(key))
            for c, name in enumerate(names, start=1):
                vals = dict(stats[name])
                it = QTableWidgetItem(fmt_num(vals[key]) if key in vals else "-")
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                s.setItem(r, c, it)
        hh = s.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for c in range(1, 1 + len(names)):
            hh.setSectionResizeMode(c, QHeaderView.Stretch)
        _fit_height(s)

    def clear(self) -> None:
        self.general.setRowCount(0)
        self.stats.setRowCount(0)
        _fit_height(self.general)
        _fit_height(self.stats)
        self.range_label.setText(tr("파일을 열면 전체 구간이 분석됩니다."))


# ---------------------------------------------------------------------------
# 창


class ViewerWindow(QMainWindow):
    current: ViewerWindow | None = None
    _loaded = Signal(str, object, object)  # 경로, LogData | None, 오류 글 | None (읽기 스레드 → 화면)

    def __init__(self, folder: Path, restore: bool = True):
        super().__init__()
        self.settings = app_settings()
        self.persist_settings = True  # 동작 확인용 실행(--quit-after)에서는 False
        self.show_errors = True  # False: 열기 실패를 확인 창 없이 상태줄에만 (동작 확인용 실행)
        self._replaced = False
        self.data: LogData | None = None
        self.range: tuple[int, int] | None = None  # 지금 분석하는 [lo, hi) (선택이 없으면 파일 전체)
        self.selected = False  # 선택 구간이 있는지
        self.prev_sel: tuple[int, int] | None = None  # 해제하기 전 선택 ([이전 선택] 용)
        self.view_history: list[tuple[float, float]] = []
        self._result = None
        self._loading = False
        self._pending: str | None = None
        self._syncing = False
        self.setWindowTitle(tr("HA-130TR 데이터 뷰어 v{ver}", ver=__version__))
        self.setAcceptDrops(True)

        # 왼쪽: 파일 목록
        self.files = FilePanel(folder)
        self.files.fileChosen.connect(self.load)

        # 가운데: 맨 위 줄 + 그래프
        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(4, 4, 4, 0)
        bar = QHBoxLayout()
        self.btn_open = QPushButton(tr("열기…"))
        self.btn_open.setToolTip(tr("CSV 파일 열기 (이 창에 끌어다 놓아도 됩니다)"))
        self.btn_open.clicked.connect(self._open_dialog)
        bar.addWidget(self.btn_open)
        self.file_label = ElidedLabel(tr("열린 파일 없음"))
        self.file_label.setStyleSheet("font-weight:bold")
        bar.addWidget(self.file_label, 1)
        self.info = muted_label("")
        bar.addWidget(self.info)
        bar.addSpacing(10)
        self.lang_box = LanguageBox()
        self.lang_box.languageChosen.connect(self._language_selected)
        bar.addWidget(self.lang_box)
        cl.addLayout(bar)
        self.hint = muted_label(
            tr("왼쪽 버튼 끌기 = 구간 선택 · 휠 = 시간축 확대/축소 · 오른쪽 버튼 끌기 = 시간축 이동")
        )
        cl.addWidget(self.hint)
        self.stack = QStackedWidget()
        self.placeholder = QLabel(tr("왼쪽 목록에서 파일을 고르거나, CSV 파일을 이 창에 끌어다 놓으세요."))
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.placeholder.setWordWrap(True)
        self.placeholder.setStyleSheet(f"color:{MUTED};font-size:11pt")
        self.stack.addWidget(self.placeholder)
        self.plot_box = QWidget()
        self.plot_layout = QVBoxLayout(self.plot_box)
        self.plot_layout.setContentsMargins(0, 0, 0, 0)
        self.stack.addWidget(self.plot_box)
        cl.addWidget(self.stack, 1)
        self.plots: list[SeriesPlot] = []
        self._proxies = []

        # 오른쪽: 구간 분석
        self.analysis = AnalysisPanel()
        a = self.analysis
        a.btn_zoom.clicked.connect(self.zoom_selection)
        a.btn_full.clicked.connect(self.full_view)
        a.btn_back.clicked.connect(self.back_view)
        a.btn_clear.clicked.connect(self.clear_selection)
        a.btn_restore.clicked.connect(self.restore_selection)
        a.btn_copy.clicked.connect(self.copy_result)
        a.btn_export.clicked.connect(self.export_selection)
        right = QScrollArea()
        right.setWidgetResizable(True)
        right.setWidget(a)
        right.setMinimumWidth(300)
        self.right_scroll = right

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.files)
        split.addWidget(center)
        split.addWidget(right)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setStretchFactor(2, 0)
        split.setChildrenCollapsible(False)
        self.setCentralWidget(split)
        self.splitter = split

        self._loaded.connect(self._on_loaded)
        self._update_buttons()
        ViewerWindow.current = self
        if restore:
            self._restore()

    # ------------------------------------------------------------ 파일 열기
    def _open_dialog(self) -> None:
        start = str(self.data.path.parent if self.data else self.files.folder)
        path, _ = QFileDialog.getOpenFileName(self, tr("CSV 파일 열기"), start, tr("CSV 파일 (*.csv);;모든 파일 (*)"))
        if path:
            self.open_file(path)

    def open_file(self, path: str) -> None:
        """파일 열기 (다른 폴더의 파일이면 목록도 그 폴더로)."""
        p = Path(path)
        if p.parent.resolve() != self.files.folder.resolve():
            self.files.set_folder(p.parent)
        self.load(str(p))

    def load(self, path: str) -> None:
        """백그라운드에서 읽고, 다 읽으면 그래프를 그린다. 읽는 중이면 끝난 뒤 마지막으로 고른 파일을 연다."""
        if self._loading:
            self._pending = path
            return
        self._loading = True
        self._pending = None
        self.statusBar().showMessage(tr("불러오는 중… {name}", name=Path(path).name))
        QApplication.setOverrideCursor(Qt.WaitCursor)

        def work():
            try:
                res, err = LogData(path), None
            except (OSError, ValueError, UnicodeDecodeError, csv.Error, MemoryError) as e:
                res, err = None, str(e) or type(e).__name__
            self._loaded.emit(path, res, err)

        threading.Thread(target=work, name="csv-load", daemon=True).start()

    @property
    def loading(self) -> bool:
        return self._loading

    def _on_loaded(self, path: str, data, err) -> None:
        self._loading = False
        QApplication.restoreOverrideCursor()
        if self._pending is not None and self._pending != path:
            nxt = self._pending
            self.load(nxt)
            return
        if err is not None:
            log.warning("CSV open failed %s: %s", path, err)
            self.statusBar().showMessage(tr("불러오기 실패: {name}", name=Path(path).name), 8000)
            if self.show_errors:
                show_message(self, tr("불러오기 실패"), f"{Path(path).name}\n\n{err}")
            return
        self.set_data(data)

    def set_data(self, d: LogData) -> None:
        self.data = d
        self.selected = False
        self.prev_sel = None
        self.view_history = []
        self._build_plots(d)
        self.stack.setCurrentWidget(self.plot_box)
        self.file_label.set_full_text(d.path.name)
        self.file_label.setToolTip(str(d.path))
        self.setWindowTitle(tr("HA-130TR 데이터 뷰어 v{ver} - {name}", ver=__version__, name=d.path.name))
        dur = d.duration
        parts = [tr("{n:,} 행", n=d.n), f"{dur:,.1f} s ({dur / 3600:.2f} h)", tr("수신 끊김 {n}회", n=d.gap_count)]
        if d.skipped:
            parts.append(tr("읽지 못한 줄 {n}", n=d.skipped))
        self.info.setText(" · ".join(parts))
        self.statusBar().showMessage(tr("열림: {path}", path=d.path), 5000)
        self.files.select_path(str(d.path))
        self.full_view(remember=False)
        self._analyze(0, d.n)
        if self.persist_settings:
            self.settings.setValue("viewer/folder", str(self.files.folder))

    def _build_plots(self, d: LogData) -> None:
        for sp in self.plots:
            self.plot_layout.removeWidget(sp)
            sp.deleteLater()
        self.plots = []
        self._proxies = []
        names = list(d.series)
        x0, x1 = 0.0, max(d.duration, 1.0)
        pad = (x1 - x0) * 0.02
        for k, name in enumerate(names):
            sp = SeriesPlot(name, SERIES_COLORS[k % len(SERIES_COLORS)])
            sp.curve.setData(d.tp, d.yp[name], connect="finite")
            sp.vb.setLimits(xMin=x0 - pad, xMax=x1 + pad, minXRange=0.05, minYRange=1.0)
            if self.plots:
                sp.plot.setXLink(self.plots[0].plot)
            sp.vb.sigSelect.connect(self._on_drag_select)
            sp.region.sigRegionChanged.connect(lambda r, sp=sp: self._region_moved(sp))
            sp.region.sigRegionChangeFinished.connect(lambda r, sp=sp: self._region_finished(sp))
            self._proxies.append(
                pg.SignalProxy(sp.pw.scene().sigMouseMoved, rateLimit=30, slot=lambda ev, sp=sp: self._mouse_moved(sp, ev[0]))
            )
            self.plot_layout.addWidget(sp, 1)
            self.plots.append(sp)
        if self.plots:
            start = d.time_str(0)[:19]
            self.plots[-1].plot.setLabel("bottom", tr("경과 시간 (s) · 시작 {start}", start=start))

    # ------------------------------------------------------------ 보기
    def _x_range(self) -> tuple[float, float]:
        x0, x1 = self.plots[0].vb.viewRange()[0]
        return float(x0), float(x1)

    def _push_view(self) -> None:
        if self.plots:
            self.view_history.append(self._x_range())
            del self.view_history[:-50]

    def _set_x(self, x0: float, x1: float) -> None:
        if x1 <= x0:
            x0, x1 = x0 - 0.5, x1 + 0.5
        self.plots[0].plot.setXRange(x0, x1, padding=0.01)
        for sp in self.plots:
            sp.plot.enableAutoRange(axis="y")

    def full_view(self, remember: bool = True) -> None:
        if not self.data or not self.plots:
            return
        if remember:
            self._push_view()
        self._set_x(0.0, max(self.data.duration, 1e-3))
        self._update_buttons()

    def zoom_selection(self) -> None:
        """선택 구간에 가로축을 맞춤 (세로축은 보이는 데이터에 저절로 맞춰짐)."""
        if not self.data or not self.range:
            return
        lo, hi = self.range
        x0, x1 = float(self.data.t[lo]), float(self.data.t[hi - 1])
        self._push_view()
        self._set_x(x0, x1 if x1 > x0 else x0 + 1e-3)
        self._update_buttons()
        if self.selected:
            self.statusBar().showMessage(
                tr("선택 구간 확대: {x0:,.3f} ~ {x1:,.3f} s ({n:,} 샘플)", x0=x0, x1=x1, n=hi - lo), 5000
            )

    def back_view(self) -> None:
        if self.view_history and self.plots:
            x0, x1 = self.view_history.pop()
            self.plots[0].plot.setXRange(x0, x1, padding=0)
            for sp in self.plots:
                sp.plot.enableAutoRange(axis="y")
        self._update_buttons()

    # ------------------------------------------------------------ 구간 선택
    def _show_region(self, x0: float, x1: float) -> None:
        self._syncing = True
        try:
            for sp in self.plots:
                sp.region.setRegion((x0, x1))
                sp.region.show()
        finally:
            self._syncing = False

    def _hide_region(self) -> None:
        for sp in self.plots:
            sp.region.hide()

    def _on_drag_select(self, x0: float, x1: float, finished: bool) -> None:
        if not self.data:
            return
        self._show_region(x0, x1)
        if finished:
            self._select_x(x0, x1)

    def _select_x(self, x0: float, x1: float) -> None:
        lo, hi = self.data.index_range(x0, x1)
        if hi - lo < 2:
            self.statusBar().showMessage(tr("선택 구간에 데이터가 2개 미만입니다. 더 넓게 끌어서 선택하세요."), 5000)
            if self.selected and self.range:  # 이전 선택으로 되돌림
                lo, hi = self.range
                self._show_region(float(self.data.t[lo]), float(self.data.t[hi - 1]))
            else:
                self._hide_region()
            return
        self._select(lo, hi)

    def _select(self, lo: int, hi: int) -> None:
        """[lo, hi) 를 선택 상태로: 모든 그래프에 파란 영역 + 분석."""
        self.selected = True
        self._show_region(float(self.data.t[lo]), float(self.data.t[hi - 1]))
        self._analyze(lo, hi)

    def _region_moved(self, sp: SeriesPlot) -> None:
        """사용자가 선택 영역을 끄는 중: 다른 그래프의 영역도 같이."""
        if self._syncing:
            return
        self._syncing = True
        try:
            rgn = sp.region.getRegion()
            for other in self.plots:
                if other is not sp:
                    other.region.setRegion(rgn)
        finally:
            self._syncing = False

    def _region_finished(self, sp: SeriesPlot) -> None:
        if self._syncing or not self.data:
            return
        x0, x1 = sp.region.getRegion()
        self._select_x(float(x0), float(x1))

    def clear_selection(self) -> None:
        """선택 해제: 파란 영역을 지우고 분석을 전체 파일로 (보기 범위는 그대로)."""
        if not self.data:
            return
        if self.selected:
            self.prev_sel = self.range
        self.selected = False
        self._hide_region()
        self._analyze(0, self.data.n)

    def restore_selection(self) -> None:
        if not self.data or self.prev_sel is None:
            return
        lo, hi = self.prev_sel
        self._select(lo, hi)
        self.statusBar().showMessage(
            tr(
                "이전 선택 복원: {x0:,.3f} ~ {x1:,.3f} s ({n:,} 샘플)",
                x0=float(self.data.t[lo]),
                x1=float(self.data.t[hi - 1]),
                n=hi - lo,
            ),
            5000,
        )

    def _analyze(self, lo: int, hi: int) -> None:
        d = self.data
        self.range = (lo, hi)
        general, stats = analyze(d, lo, hi)
        self._result = (general, stats)
        self.analysis.show_result(general, stats, whole=not self.selected)
        self._update_buttons()

    def _update_buttons(self) -> None:
        a = self.analysis
        has = self.data is not None
        a.btn_zoom.setEnabled(has and self.selected)
        a.btn_full.setEnabled(has)
        a.btn_back.setEnabled(has and bool(self.view_history))
        a.btn_clear.setEnabled(has and self.selected)
        a.btn_restore.setEnabled(has and not self.selected and self.prev_sel is not None)
        a.btn_copy.setEnabled(has)
        a.btn_export.setEnabled(has)

    # ------------------------------------------------------------ 결과
    def copy_result(self) -> None:
        if not self.data or not self._result:
            return
        QGuiApplication.clipboard().setText(result_text(self.data, *self._result))
        self.statusBar().showMessage(tr("분석 결과를 클립보드에 복사했습니다 (Excel 에 Ctrl+V)."), 5000)

    def export_selection(self) -> None:
        if not self.data or not self.range:
            return
        d = self.data
        lo, hi = self.range
        default = d.path.parent / f"{d.path.stem}_{d.t[lo]:.0f}s-{d.t[hi - 1]:.0f}s.csv"
        path, _ = QFileDialog.getSaveFileName(self, tr("선택 구간 저장"), str(default), tr("CSV 파일 (*.csv)"))
        if not path:
            return
        try:
            d.export(path, lo, hi)
        except OSError as e:
            show_message(self, tr("저장 실패"), f"{path}\n\n{e}")
            return
        self.statusBar().showMessage(tr("저장: {path} ({n:,} 행)", path=path, n=hi - lo), 8000)
        self.files.refresh()

    # ------------------------------------------------------------ 커서
    def _mouse_moved(self, sp: SeriesPlot, pos) -> None:
        d = self.data
        if d is None or not sp.vb.sceneBoundingRect().contains(pos):
            return
        i = d.nearest(sp.vb.mapSceneToView(pos).x())
        x = float(d.t[i])
        when = d.time_str(i)[11:]
        for p in self.plots:
            p.cursor.setPos(x)
            p.cursor.show()
            v = d.series[p.name][i]
            txt = "-" if v != v else f"{v:,.1f}"
            p.cursor_label.setText(f"{x:,.3f} s ({when}): {txt}")

    # ------------------------------------------------------------ 끌어다 놓기
    @staticmethod
    def _drop_path(mime) -> str | None:
        for u in mime.urls():
            if u.isLocalFile() and u.toLocalFile().lower().endswith(".csv"):
                return u.toLocalFile()
        return None

    def dragEnterEvent(self, ev) -> None:
        if self._drop_path(ev.mimeData()):
            ev.acceptProposedAction()

    def dropEvent(self, ev) -> None:
        p = self._drop_path(ev.mimeData())
        if p:
            ev.acceptProposedAction()
            self.open_file(p)

    # ------------------------------------------------------------ 언어
    def _language_selected(self, lang: str) -> None:
        set_language(lang)
        if self.persist_settings:
            self.settings.setValue("language", lang)
        QTimer.singleShot(0, self._rebuild)

    def _rebuild(self) -> None:
        new = ViewerWindow(self.files.folder, restore=False)
        new.persist_settings = self.persist_settings
        new.show_errors = self.show_errors
        new._take_state_from(self)
        new.show()
        self._replaced = True
        self.close()
        self.deleteLater()
        new.statusBar().showMessage(tr("화면 언어: {name}", name=LANGUAGES[get_language()]), 3000)

    def _take_state_from(self, old: ViewerWindow) -> None:
        """다시 읽지 않고 파일, 선택, 보기 범위를 넘겨받는다."""
        if old.isMaximized():
            self.setGeometry(old.normalGeometry())
            self.setWindowState(self.windowState() | Qt.WindowMaximized)
        else:
            self.setGeometry(old.geometry())
        self.splitter.restoreState(old.splitter.saveState())
        if old.data is None:
            return
        self.set_data(old.data)
        self.files.select_path(str(old.data.path))
        if old.selected and old.range:
            self._select(*old.range)
        self.prev_sel = old.prev_sel
        x0, x1 = old._x_range()
        self.plots[0].plot.setXRange(x0, x1, padding=0)
        self.view_history = list(old.view_history)
        self._update_buttons()

    # ------------------------------------------------------------ 창 크기 / 설정
    def _restore(self) -> None:
        g = self.settings.value("viewer/geometry")
        if g is None or not self.restoreGeometry(g):
            scr = QGuiApplication.primaryScreen().availableGeometry()
            w, h = min(1500, scr.width() - 20), min(900, scr.height() - 40)
            self.resize(w, h)
            self.move(scr.left() + (scr.width() - w) // 2, scr.top() + max(0, (scr.height() - h - 40) // 2))
            self.splitter.setSizes([330, w - 330 - 360, 360])
        else:
            v = self.settings.value("viewer/splitter")
            if v is not None:
                self.splitter.restoreState(v)

    def closeEvent(self, ev) -> None:
        if not self._replaced and self.persist_settings:
            self.settings.setValue("viewer/geometry", self.saveGeometry())
            self.settings.setValue("viewer/splitter", self.splitter.saveState())
            self.settings.setValue("viewer/folder", str(self.files.folder))
        ev.accept()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="data_viewer", description="HA-130TR 데이터 뷰어 / 구간 분석")
    ap.add_argument("path", nargs="?", help="CSV 폴더, 또는 열 CSV 파일 (기본: 마지막으로 본 폴더, 처음에는 프로그램 옆 data)")
    ap.add_argument("--lang", choices=["ko", "en"], help="화면 언어 (기본: 마지막으로 고른 언어)")
    ap.add_argument("--quit-after", type=float, default=0.0, help="N 초 후 자동 종료 (동작 확인용)")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    log_path = setup_logging("viewer.log")
    app = create_app("HA130TR.Viewer", args.lang)
    install_excepthook(log, None, log_path)

    file = None
    if args.path:
        p = Path(args.path).expanduser().resolve()
        if p.is_file():
            folder, file = p.parent, str(p)
        else:
            folder = p
    else:
        saved = str(app_settings().value("viewer/folder", "") or "")
        folder = Path(saved) if saved and Path(saved).is_dir() else DEFAULT_DATA_DIR

    loaded = []
    win = ViewerWindow(folder)
    win._loaded.connect(lambda path, data, err: loaded.append(data is not None))
    if args.quit_after > 0:
        win.persist_settings = False
        win.show_errors = False  # 확인 창이 떠 있으면 자동 종료가 안 되므로
    win.show()
    if file:
        win.load(file)
    if args.quit_after > 0:
        QTimer.singleShot(int(args.quit_after * 1000), lambda: ViewerWindow.current and ViewerWindow.current.close())
    rc = app.exec()
    if args.quit_after > 0 and file and not any(loaded):
        return 2  # 동작 확인용 실행에서 파일을 못 열었음
    return rc
