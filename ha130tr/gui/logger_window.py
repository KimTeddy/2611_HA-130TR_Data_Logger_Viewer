"""HA-130TR 로거 창: 장비 연결, 실시간 그래프, [기록 시작] ~ [기록 종료] 동안 CSV 저장.

    python ha130tr_logger.py                    # 창 (포트를 고르고 [연결])
    python ha130tr_logger.py --port COM4        # 시작하면서 COM4 에 연결
    python ha130tr_logger.py --sim              # 가상 장비(SIM)로 연결 (장비 없이 연습)

수신·그래프는 연결되어 있는 동안 항상 동작하고, 기록 중일 때만 CSV 에 쓴다.
장비 연결(LoggerController)은 창과 따로 있어서, 화면 언어를 바꿔 창을 다시 만들어도 연결과 기록이 이어진다.
"""

from __future__ import annotations

import argparse
import logging
import sys
import threading
from datetime import datetime
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QObject, QProcess, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import APP_DIR, DEFAULT_DATA_DIR, __version__
from ..events import EventLog
from ..i18n import LANGUAGES, get_language, set_language, tr
from ..receiver import (
    BAUDS,
    CHANNELS,
    DEFAULT_UNIT,
    NO_DATA_SEC,
    PARITY,
    SIM_PORT,
    UNITS,
    PortSettings,
    Receiver,
    list_ports,
    read_loop,
)
from ..recorder import GAP_MS, Recorder, name_preview, summary_lines, unique_path, value_columns
from .app import app_settings, create_app, install_excepthook, setup_logging
from .widgets import (
    LEFT_AXIS_WIDTH,
    MUTED,
    REC,
    RPM_COLOR,
    TORQUE_COLOR,
    ElidedLabel,
    LanguageBox,
    Led,
    LogPanel,
    ValueLabel,
    ask_yes_no,
    bold_label,
    fmt_elapsed,
    muted_label,
    open_folder,
    rec_button_style,
    show_message,
)

log = logging.getLogger("ha130tr.logger")
pg.setConfigOptions(antialias=False, background="w", foreground="k")

WINDOWS_S = (5, 10, 30, 60, 120, 300, 600)  # 그래프 표시 구간 선택지 (초)
REC_BRUSH = (208, 59, 59, 38)  # 기록한 구간 배경 (연한 빨강)
# 기록 단축키: 시작과 종료를 다른 키로 (같은 키를 두 번 눌러도 반대 동작이 되지 않게). 창 안 어느 칸에 있어도 동작
START_KEY = "F5"
STOP_KEY = "F6"


# ---------------------------------------------------------------------------
# 장비 연결 + 기록 (창과 따로 있어 언어를 바꿔 창을 다시 만들어도 이어짐)


class LoggerController(QObject):
    connectedChanged = Signal(bool)
    recordingChanged = Signal(bool)
    eventsArrived = Signal(list)

    def __init__(self, unit: str = DEFAULT_UNIT, record_dir=DEFAULT_DATA_DIR, parent=None):
        super().__init__(parent)
        self.events = EventLog()
        self.recorder = Recorder()
        self.rx = Receiver(self.recorder, self.events)
        self.unit = unit if unit in UNITS else DEFAULT_UNIT
        self.record_dir = Path(record_dir)
        self.port: PortSettings | None = None
        self._stop: threading.Event | None = None
        self._thread: threading.Thread | None = None
        self.segments: list[list] = []  # 기록한 구간 [시작 경과초, 끝 경과초 또는 None] → 그래프 빨간 배경
        self.last_summary: dict | None = None
        self._seq = 0
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._poll)
        self._timer.start()

    @property
    def connected(self) -> bool:
        return self._thread is not None

    def _poll(self) -> None:
        ev = self.events.since(self._seq)
        if ev:
            self._seq = ev[-1].seq
            self.eventsArrived.emit(ev)
        # 수신 스레드가 예상하지 못한 오류로 끝났으면 연결 해제로 바꿔 둔다
        if self._thread is not None and not self._thread.is_alive():
            self.events.error(tr("수신이 멈췄습니다. 다시 연결하세요."))
            self.disconnect_port()

    # ------------------------------------------------------------ 연결
    def connect_port(self, ps: PortSettings) -> bool:
        if self.connected:
            return True
        try:
            ser = ps.open()
        except Exception as e:  # SerialException, OSError, ValueError (잘못된 포트 이름)
            self.events.error(tr("{port} 를 열 수 없습니다: {e}", port=ps.port, e=e))
            self.events.warn(tr("Tera Term 등 다른 프로그램이 포트를 쓰고 있으면 먼저 닫아 주세요."))
            return False
        self.port = ps
        self.rx.link_up()
        self.rx.start_clock()
        stop = threading.Event()
        th = threading.Thread(
            target=read_loop, args=(ps.open, ser, self.rx, stop, self.events), name="serial-rx", daemon=True
        )
        self._stop, self._thread = stop, th
        th.start()
        self.events.info(tr("{desc} 연결됨", desc=ps.describe()))
        self.connectedChanged.emit(True)
        return True

    def disconnect_port(self) -> None:
        if self._thread is None:
            return
        if self.recorder.active:
            self.stop_recording()
        self._stop.set()
        self._thread.join(timeout=2.0)
        self._thread = self._stop = None
        self.rx.stop_clock()
        self.events.info(tr("연결 해제: {port}", port=self.port.port if self.port else "-"))
        self.connectedChanged.emit(False)

    def link_state(self) -> tuple[str, str]:
        """(LED 색, 상태 글)"""
        if not self.connected:
            return "off", tr("연결 안 됨")
        rx = self.rx
        if not rx.port_open:
            return "red", tr("연결 끊김 — 다시 연결하는 중…")
        silent = rx.silent_s()
        if silent > NO_DATA_SEC:
            return "yellow", tr("{sec:.0f}초째 수신 없음", sec=silent)
        if rx.cycles == rx.cycles_at_connect:
            return "yellow", tr("데이터 기다리는 중…")
        p = rx.period_ms()
        if self.port is not None and self.port.port.upper() == SIM_PORT:  # 가짜 데이터를 실제로 착각하지 않게
            return "green", tr("가상 장비 · 수신 중 · {hz:.1f} Hz", hz=1000.0 / p) if p else tr("가상 장비 · 수신 중")
        return "green", tr("수신 중 · {hz:.1f} Hz", hz=1000.0 / p) if p else tr("수신 중")

    # ------------------------------------------------------------ 기록
    def start_recording(self, suffix: str) -> Path:
        """기록 시작. 파일을 만들 수 없으면 OSError."""
        if self.recorder.active:
            return self.recorder.path
        self.record_dir.mkdir(parents=True, exist_ok=True)
        path = unique_path(self.record_dir, datetime.now(), suffix)
        self.recorder.start(path, value_columns(self.unit))
        self.segments.append([self.rx.elapsed(), None])
        self.events.info(tr("기록 시작: {path}", path=path))
        self.recordingChanged.emit(True)
        return path

    def stop_recording(self) -> dict | None:
        s = self.recorder.stop()
        if s is None:
            return None
        if self.segments and self.segments[-1][1] is None:
            self.segments[-1][1] = self.rx.elapsed()
        self.last_summary = s
        self.events.info(tr("기록 종료: {name} — {summary}", name=s["path"].name, summary=" · ".join(summary_lines(s))))
        self.recordingChanged.emit(False)
        return s

    def clear_plot(self) -> None:
        self.rx.clear_plot()
        self.segments = [s for s in self.segments if s[1] is None]  # 기록 중인 구간만 남김

    def shutdown(self) -> None:
        self.stop_recording()
        self.disconnect_port()
        self._timer.stop()
        self._poll()


# ---------------------------------------------------------------------------
# 상단 연결 바


class ConnectionBar(QWidget):
    connectRequested = Signal(object)  # PortSettings
    disconnectRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # 장비는 8N1 고정이라 화면에는 두지 않고 명령줄 옵션(--parity 등)으로만 바꾼다
        self.parity, self.databits, self.stopbits = "N", 8, 1
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)

        lay.addWidget(QLabel(tr("포트")))
        self.port = QComboBox()
        self.port.setMinimumWidth(250)
        self.port.setToolTip(tr("USB-시리얼 변환기의 COM 포트. 목록 맨 끝의 SIM 은 가상 장비입니다 (장비 없이 연습·시험)."))
        lay.addWidget(self.port)
        self.refresh = QToolButton()
        self.refresh.setText("↻")
        self.refresh.setToolTip(tr("포트 목록 새로고침"))
        self.refresh.clicked.connect(self.refresh_ports)
        lay.addWidget(self.refresh)

        lay.addSpacing(8)
        lay.addWidget(QLabel(tr("통신 속도")))
        self.baud = QComboBox()
        for b in BAUDS:
            self.baud.addItem(f"{b} bps", b)
        self.baud.setCurrentIndex(self.baud.findData(9600))
        self.baud.setToolTip(tr("장비 F-10 설정과 같게 (기본 9600 bps)"))
        lay.addWidget(self.baud)

        lay.addSpacing(8)
        lay.addWidget(QLabel(tr("토크 단위")))
        self.unit = QComboBox()
        for u in UNITS:
            self.unit.addItem(u, u)
        self.unit.setToolTip(
            tr("장비 F-13 단위 설정과 같게 고르세요.\n장비는 단위를 보내지 않으므로 CSV 열 이름과 그래프에만 쓰입니다.")
        )
        lay.addWidget(self.unit)

        lay.addSpacing(8)
        self.btn_connect = QPushButton(tr("연결"))
        self.btn_connect.setMinimumWidth(90)
        self.btn_connect.clicked.connect(self._toggle)
        lay.addWidget(self.btn_connect)

        lay.addSpacing(12)
        self.led = Led(16)
        lay.addWidget(self.led)
        self.link_text = QLabel(tr("연결 안 됨"))
        self.link_text.setMinimumWidth(190)
        lay.addWidget(self.link_text)
        lay.addStretch(1)

        self._connected = False
        self.refresh_ports()

    def refresh_ports(self) -> None:
        cur = self.port.currentData()
        self.port.clear()
        for dev, desc in list_ports():
            self.port.addItem(f"{dev} — {desc}" if desc else dev, dev)
        if self.port.count() == 0:  # 실제 포트가 없을 때 가상 장비가 첫 항목(기본 선택)이 되지 않게
            self.port.addItem(tr("포트 없음 — USB 변환기를 꽂고 ↻"), None)
        self.port.addItem(tr("SIM — 가상 장비 (장비 없이 연습)"), SIM_PORT)
        if cur is not None:
            self.select_port(cur)

    def select_port(self, device: str) -> bool:
        """포트 선택. 목록에 없으면 선택을 바꾸지 않고 False (대소문자 무시: com5 = COM5)."""
        want = str(device).upper()
        i = next((k for k in range(self.port.count()) if str(self.port.itemData(k)).upper() == want), -1)
        if i >= 0:
            self.port.setCurrentIndex(i)
        return i >= 0

    def settings(self) -> PortSettings | None:
        port = self.port.currentData()
        if port is None:
            return None
        return PortSettings(port, int(self.baud.currentData()), self.parity, self.databits, self.stopbits)

    def _toggle(self) -> None:
        if self._connected:
            self.disconnectRequested.emit()
        else:
            ps = self.settings()
            if ps is not None:
                self.connectRequested.emit(ps)

    def set_connected(self, on: bool) -> None:
        self._connected = on
        self.btn_connect.setText(tr("연결 해제") if on else tr("연결"))
        for w in (self.port, self.refresh, self.baud):
            w.setEnabled(not on)
        if not on:
            self.led.set_state("off")
            self.link_text.setText(tr("연결 안 됨"))

    def set_link(self, led: str, text: str) -> None:
        self.led.set_state(led)
        if self.link_text.text() != text:
            self.link_text.setText(text)


# ---------------------------------------------------------------------------
# 왼쪽 칸


class CurrentPanel(QGroupBox):
    """현재 값 (큰 글씨) + 수신 주기."""

    def __init__(self, parent=None):
        super().__init__(tr("현재 값"), parent)
        g = QGridLayout(self)
        g.setColumnStretch(1, 1)
        self.torque = ValueLabel("-", min_chars=9, big=True)
        self.rpm = ValueLabel("-", min_chars=9, big=True)
        self.torque_unit = QLabel(DEFAULT_UNIT)
        self.period = ValueLabel("-", min_chars=9)
        self.hz = muted_label("")
        self.cycles = ValueLabel("0", min_chars=9)
        self.bad = muted_label("")
        rows = [
            (tr("토크"), self.torque, self.torque_unit),
            (tr("회전수"), self.rpm, QLabel("rpm")),
            (tr("수신 주기"), self.period, self.hz),
            (tr("받은 사이클"), self.cycles, self.bad),
        ]
        for r, (name, value, unit) in enumerate(rows):
            g.addWidget(QLabel(name), r, 0)
            g.addWidget(value, r, 1)
            g.addWidget(unit, r, 2)
        self.setToolTip(tr("장비가 보낸 마지막 값. 2초 넘게 수신이 없으면 회색으로 바뀝니다."))

    def update_values(self, ctl: LoggerController) -> None:
        rx = ctl.rx
        stale = not ctl.connected or not rx.port_open or rx.silent_s() > NO_DATA_SEC
        t, r = rx.latest["1"], rx.latest["2"]
        self.torque.set("-" if t is None else f"{t:.1f}", stale)
        self.rpm.set("-" if r is None else f"{r:.1f}", stale)
        if self.torque_unit.text() != ctl.unit:
            self.torque_unit.setText(ctl.unit)
        p = rx.period_ms()
        self.period.set("-" if p is None else f"{p:.1f} ms", stale)
        self.hz.setText("" if p is None else f"{1000.0 / p:.2f} Hz")
        self.cycles.set(f"{rx.cycles:,}", stale)
        self.bad.setText(tr("형식 오류 {n}줄", n=rx.bad_lines) if rx.bad_lines else "")


class RecordPanel(QGroupBox):
    """접미사, 파일 이름 미리보기, 저장 폴더, [기록 시작/종료]."""

    toggleRequested = Signal()  # 버튼: 기록 중이 아니면 시작, 기록 중이면 종료
    startRequested = Signal()  # 접미사 칸에서 Enter: 시작만
    changeDirRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(tr("CSV 기록"), parent)
        g = QGridLayout(self)
        g.setColumnStretch(1, 1)
        g.addWidget(QLabel(tr("파일 이름 접미사")), 0, 0)
        self.suffix = QLineEdit()
        self.suffix.setPlaceholderText(tr("예: 시험1 (비우면 붙이지 않음)"))
        self.suffix.setToolTip(tr("파일 이름 끝에 _접미사 로 붙습니다. Enter = 기록 시작."))
        self.suffix.returnPressed.connect(self._enter)
        g.addWidget(self.suffix, 0, 1, 1, 2)
        self.preview = ElidedLabel("")
        self.preview.setStyleSheet(f"color:{MUTED}")
        g.addWidget(self.preview, 1, 0, 1, 3)

        g.addWidget(QLabel(tr("저장 폴더")), 2, 0)
        self.dir_label = ElidedLabel("")
        g.addWidget(self.dir_label, 2, 1, 1, 2)
        row = QHBoxLayout()
        self.btn_dir = QPushButton(tr("변경…"))
        self.btn_dir.clicked.connect(self.changeDirRequested)
        self.btn_open_dir = QPushButton(tr("폴더 열기"))
        row.addWidget(self.btn_dir)
        row.addWidget(self.btn_open_dir)
        row.addStretch(1)
        g.addLayout(row, 3, 1, 1, 2)

        self.btn_rec = QPushButton(tr("● 기록 시작 ({key})", key=START_KEY))
        self.btn_rec.setToolTip(tr("단축키: {start} = 기록 시작, {stop} = 기록 종료", start=START_KEY, stop=STOP_KEY))
        self.btn_rec.setMinimumHeight(42)
        self.btn_rec.setStyleSheet(rec_button_style(False))
        self.btn_rec.clicked.connect(self.toggleRequested)
        g.addWidget(self.btn_rec, 4, 0, 1, 3)
        self.state = QLabel("")
        self.state.setWordWrap(True)
        g.addWidget(self.state, 5, 0, 1, 3)
        self.suffix.textChanged.connect(lambda _t: self.update_preview(None))
        self.update_preview(None)

    def _enter(self) -> None:
        self.startRequested.emit()

    def update_preview(self, recording_path: Path | None) -> None:
        if recording_path is not None:
            self.preview.set_full_text(tr("기록 파일: {name}", name=recording_path.name))
            self.preview.setStyleSheet(f"color:{REC}")
        else:
            self.preview.set_full_text(f"→ {name_preview(self.suffix.text())}")
            self.preview.setStyleSheet(f"color:{MUTED}")

    def set_dir(self, path: Path) -> None:
        self.dir_label.set_full_text(str(path))

    def update_state(self, ctl: LoggerController) -> None:
        rec = ctl.recorder
        if rec.active:
            txt = tr("■ 기록 종료 ({key})   {t}", key=STOP_KEY, t=fmt_elapsed(rec.elapsed_s))
            state = tr("● 기록 중 · {n:,} 행", n=rec.count)
            color = REC
        else:
            txt = tr("● 기록 시작 ({key})", key=START_KEY)
            state = tr("대기 중 (수신·그래프는 동작, 저장 안 함)") if ctl.connected else tr("장비에 연결하면 기록할 수 있습니다.")
            color = MUTED
        if txt != self.btn_rec.text():
            self.btn_rec.setText(txt)
            self.btn_rec.setStyleSheet(rec_button_style(rec.active))
        if state != self.state.text():
            self.state.setText(state)
            self.state.setStyleSheet(f"color:{color}" + (";font-weight:bold" if rec.active else ""))
        self.btn_rec.setEnabled(ctl.connected or rec.active)
        self.suffix.setEnabled(not rec.active)  # 파일 이름은 기록 시작 때 정해지므로
        self.btn_dir.setEnabled(not rec.active)


class LastPanel(QGroupBox):
    """마지막으로 기록한 파일 요약 + [뷰어로 열기]."""

    def __init__(self, parent=None):
        super().__init__(tr("마지막 기록"), parent)
        lay = QVBoxLayout(self)
        self.name = ElidedLabel(tr("아직 기록한 파일이 없습니다."))
        lay.addWidget(self.name)
        self.detail = muted_label("", wrap=True)
        lay.addWidget(self.detail)
        row = QHBoxLayout()
        self.btn_view = QPushButton(tr("뷰어로 열기"))
        self.btn_view.setEnabled(False)
        self.btn_view.setToolTip(tr("기록을 마치면 그 파일을 데이터 뷰어로 열 수 있습니다."))
        row.addWidget(self.btn_view)
        row.addStretch(1)
        lay.addLayout(row)
        self.path: Path | None = None

    def show_summary(self, s: dict | None) -> None:
        if s is None:
            return
        self.path = Path(s["path"])
        self.name.set_full_text(self.path.name)
        self.name.setToolTip(str(self.path))
        self.detail.setText("\n".join(summary_lines(s)))
        self.btn_view.setEnabled(True)
        self.btn_view.setToolTip(tr("마지막으로 기록한 파일을 데이터 뷰어로 엽니다: {name}", name=self.path.name))


# ---------------------------------------------------------------------------
# 실시간 그래프


def with_gaps(t: np.ndarray, y: np.ndarray, gap_s: float):
    """수신이 gap_s 넘게 끊긴 곳에 NaN 을 넣어 선을 끊는다."""
    if len(t) < 2:
        return t, y
    gi = np.where(np.diff(t) > gap_s)[0] + 1
    if not len(gi):
        return t, y
    return np.insert(t, gi, t[gi - 1]), np.insert(y, gi, np.nan)


class _LivePlot:
    def __init__(self, color: str, min_span: float):
        self.pw = pg.PlotWidget()
        self.pw.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.pw.setMinimumHeight(110)
        p = self.pw.getPlotItem()
        p.showGrid(x=True, y=True, alpha=0.25)
        # 값이 작을 때 'mkgf' 처럼 SI 접두어가 붙는 것 방지
        p.getAxis("left").enableAutoSIPrefix(False)
        p.getAxis("bottom").enableAutoSIPrefix(False)
        p.getAxis("left").setWidth(LEFT_AXIS_WIDTH)
        p.setClipToView(True)
        p.setDownsampling(auto=True, mode="peak")
        p.setMenuEnabled(False)
        p.hideButtons()  # 'A'(자동 범위) 버튼 대신 [▶ 실시간] 버튼 사용
        # 마우스 휠/끌기는 시간축만 확대·이동. 세로축은 항상 '보이는 구간의 데이터' 에 자동으로 맞춤
        vb = p.getViewBox()
        vb.setMouseEnabled(x=True, y=False)
        vb.setAutoVisible(y=True)
        vb.setLimits(minYRange=min_span)
        self.vb = vb
        self.plot = p
        self.curve = p.plot(pen=pg.mkPen(color, width=1.5))
        self.regions: list[pg.LinearRegionItem] = []

    def sync_regions(self, segs, t_end: float) -> None:
        """기록한 구간을 빨간 배경으로 (구간 수가 바뀌면 다시 만들고, 기록 중인 구간은 끝을 늘림)."""
        while len(self.regions) > len(segs):
            self.plot.removeItem(self.regions.pop())
        while len(self.regions) < len(segs):
            r = pg.LinearRegionItem(
                orientation="vertical", movable=False, brush=pg.mkBrush(*REC_BRUSH), pen=pg.mkPen(None)
            )
            r.setZValue(-10)
            self.plot.addItem(r, ignoreBounds=True)
            self.regions.append(r)
        for r, (a, b) in zip(self.regions, segs):
            want = (a, t_end if b is None else b)
            if tuple(r.getRegion()) != want:
                r.setRegion(want)


class LivePlotPanel(QWidget):
    def __init__(self, ctl: LoggerController, window_s: float = 30, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        bar.setContentsMargins(0, 0, 6, 0)
        bar.addWidget(QLabel(tr("표시 구간")))
        self.window = QComboBox()
        for s in WINDOWS_S:
            self.window.addItem(f"{s} s", s)
        bar.addWidget(self.window)
        self.pause = QCheckBox(tr("일시정지"))
        bar.addWidget(self.pause)
        self.btn_live = QPushButton(tr("▶ 실시간"))
        self.btn_live.setToolTip(
            tr(
                "확대·이동해서 멈춘 보기를 풀고 최신 데이터를 따라갑니다.\n"
                "그래프 위에서 마우스 휠 = 시간축 확대/축소, 끌기 = 시간축 이동.\n"
                "축소하거나 오른쪽 끝(최신)이 보이게 두면 계속 실시간으로 따라갑니다."
            )
        )
        self.btn_live.clicked.connect(self._go_live)
        bar.addWidget(self.btn_live)
        self.btn_clear = QPushButton(tr("지우기"))
        self.btn_clear.setToolTip(tr("그래프의 지난 데이터를 지웁니다 (저장한 CSV 는 그대로)."))
        self.btn_clear.clicked.connect(self._clear)
        bar.addWidget(self.btn_clear)
        bar.addStretch(1)
        self.info = muted_label("")
        bar.addWidget(self.info)
        lay.addLayout(bar)

        self.plots = [_LivePlot(TORQUE_COLOR, 1.0), _LivePlot(RPM_COLOR, 1.0)]
        self.plots[1].plot.setXLink(self.plots[0].plot)
        self.plots[1].plot.setLabel("left", tr("회전수"), units="rpm")
        self.plots[1].plot.setLabel("bottom", tr("경과 시간 (s) · 빨간 배경 = 기록한 구간"))
        for pl in self.plots:
            pl.vb.sigRangeChangedManually.connect(lambda _mask, pl=pl: self._on_user_range(pl))
            lay.addWidget(pl.pw, 1)
        self._unit = None
        self.set_unit(ctl.unit)

        # 시간축 보기 상태
        #  follow=True : 오른쪽 끝을 최신 데이터에 고정하고 span 초 만큼 보여 줌 (실시간)
        #  follow=False: 사용자가 확대/이동한 구간을 그대로 둠
        self._follow = True
        self._span = float(window_s)
        self._t_pause: float | None = None
        self._dirty = True
        self._last_x: tuple[float, float] | None = None
        i = self.window.findData(int(window_s)) if int(window_s) == window_s else -1
        if i < 0:
            self.window.addItem(f"{window_s:g} s", window_s)
            i = self.window.count() - 1
        self.window.setCurrentIndex(i)
        self.window.currentIndexChanged.connect(lambda _i: self._window_changed())
        self.pause.toggled.connect(lambda _on: self._mark_dirty())

    def set_unit(self, unit: str) -> None:
        if unit != self._unit:
            self._unit = unit
            self.plots[0].plot.setLabel("left", tr("토크"), units=unit)

    def take_state_from(self, old: LivePlotPanel) -> None:
        """언어를 바꿔 창을 다시 만들 때 이전 그래프의 보기 상태를 넘겨받는다."""
        self.window.blockSignals(True)
        if self.window.count() < old.window.count():
            self.window.addItem(old.window.itemText(old.window.count() - 1), old.window.itemData(old.window.count() - 1))
        self.window.setCurrentIndex(old.window.currentIndex())
        self.window.blockSignals(False)
        self._t_pause = old._t_pause
        self.pause.setChecked(old.pause.isChecked())
        self._follow, self._span = old._follow, old._span
        if not old._follow:
            x0, x1 = old.plots[0].vb.viewRange()[0]
            self.plots[0].plot.setXRange(x0, x1, padding=0)
        self._dirty = True

    def window_s(self) -> float:
        return float(self.window.currentData())

    # ------------------------------------------------------------ 보기
    def _mark_dirty(self) -> None:
        self._dirty = True

    def _t_ref(self) -> float:
        """보기의 기준 시각 (일시정지 중이면 멈춘 순간)."""
        now = self.ctl.rx.elapsed()
        if self.pause.isChecked():
            if self._t_pause is None:
                self._t_pause = now
            return self._t_pause
        self._t_pause = None
        return now

    def _window_changed(self) -> None:
        self._span = self.window_s()
        self._follow = True
        self._dirty = True
        self.refresh()

    def _go_live(self) -> None:
        self._follow = True
        self._span = self.window_s()
        if self.pause.isChecked():
            self.pause.setChecked(False)
        self._dirty = True
        self.refresh()

    def _on_user_range(self, pl: _LivePlot) -> None:
        """마우스 휠/끌기로 시간축이 바뀜.

        오른쪽 끝이 최신 데이터까지 보이면(축소, 오른쪽으로 이동) 그 폭으로 계속 실시간,
        최신 데이터가 화면 밖이면(확대, 왼쪽으로 이동) 그 구간에 멈춰 둔다.
        """
        x0, x1 = pl.vb.viewRange()[0]
        t_ref = self._t_ref()
        span = max(0.5, x1 - x0)
        if x1 >= t_ref - (0.02 * span + 0.05):
            self._follow = True
            self._span = span
        else:
            self._follow = False
        self._dirty = True
        self.refresh()

    def _clear(self) -> None:
        self.ctl.clear_plot()
        self._t_pause = None
        self._follow = True
        self._span = self.window_s()
        self._dirty = True
        self.refresh()

    def refresh(self) -> None:
        """창 타이머에서 호출: 실시간이면 최신 구간을 그리고, 일시정지 중이면 보기가 바뀔 때만 다시 그린다."""
        rx = self.ctl.rx
        t_ref = self._t_ref()
        paused = self.pause.isChecked()
        if self._follow:
            span = self._span
            x0, x1 = (0.0, span) if t_ref < span else (t_ref - span, t_ref)
            if self._last_x != (x0, x1):
                self._last_x = (x0, x1)
                self.plots[0].plot.setXRange(x0, x1, padding=0)
        else:
            x0, x1 = self.plots[0].vb.viewRange()[0]
            self._last_x = None
        if not paused or self._dirty:
            self._dirty = False
            t, v = rx.arrays()
            if paused:
                k = int(np.searchsorted(t, t_ref, "right"))
                t = t[:k]
                v = {ch: a[:k] for ch, a in v.items()}
            for pl, ch in zip(self.plots, CHANNELS):
                tt, yy = with_gaps(t, v[ch], GAP_MS / 1000.0)
                pl.curve.setData(tt, yy, connect="finite")
        segs = [list(s) for s in self.ctl.segments]
        for pl in self.plots:
            pl.sync_regions(segs, t_ref)
        self.btn_live.setEnabled(not (self._follow and not paused))
        if self._follow and not paused:
            state = tr("실시간 · 보기 {w:.3g} s", w=x1 - x0)
        elif paused:
            state = tr("일시정지 · 보기 {w:.3g} s", w=x1 - x0)
        else:
            state = tr("멈춘 구간 · 보기 {w:.3g} s", w=x1 - x0)
        if state != self.info.text():
            self.info.setText(state)


# ---------------------------------------------------------------------------
# 창


def viewer_command(path: Path) -> tuple[str, list[str]]:
    """데이터 뷰어 실행 명령: exe 로 실행 중이면 옆의 HA130TR-Viewer.exe, 아니면 data_viewer.py."""
    if getattr(sys, "frozen", False):
        return str(APP_DIR / "HA130TR-Viewer.exe"), [str(path)]
    py = Path(sys.executable)
    pyw = py.with_name("pythonw.exe")
    return str(pyw if pyw.exists() else py), [str(APP_DIR / "data_viewer.py"), str(path)]


class LoggerWindow(QMainWindow):
    # 지금 살아 있는 창. 언어를 바꾸면 창을 새로 만들어 바꿔 끼운다.
    current: LoggerWindow | None = None
    LAYOUT_VERSION = 1  # 배치가 바뀌면 올려서, 이전 버전에서 저장된 창 크기/분할 비율을 무시하게 함
    LOG_HEIGHT = 170  # 오른쪽 아래 이벤트 로그 기본 높이
    LEFT_MIN_W = 360  # 왼쪽 칸 최소 폭

    def __init__(self, ctl: LoggerController, window_s: float = 30, restore: bool = True):
        """restore=False: 설정을 읽지 않음 (언어 변경 시 이전 창에서 상태를 넘겨받음)."""
        super().__init__()
        self.ctl = ctl
        self.settings = app_settings()
        self.persist_settings = True  # 동작 확인용 실행(--quit-after)에서는 False
        self._replaced = False  # 언어 변경으로 새 창에 자리를 넘겼음
        self.setWindowTitle(tr("HA-130TR 로거 v{ver}", ver=__version__))

        # 상단 바: 연결 | 언어
        self.conn = ConnectionBar()
        self.conn.unit.setCurrentIndex(max(0, self.conn.unit.findData(ctl.unit)))
        self.lang_box = LanguageBox()
        top = QWidget()
        tl = QHBoxLayout(top)
        tl.setContentsMargins(4, 3, 8, 3)
        tl.addWidget(self.conn, 1)
        tl.addWidget(self.lang_box)
        self.setMenuWidget(top)
        self.toolbar = top

        # 왼쪽: 현재 값 + 기록 + 마지막 기록
        self.current_panel = CurrentPanel()
        self.record = RecordPanel()
        self.record.set_dir(ctl.record_dir)
        self.last = LastPanel()
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addWidget(self.current_panel)
        ll.addWidget(self.record)
        ll.addWidget(self.last)
        ll.addStretch(1)
        # 값이 커지거나 기록 시간이 길어져도 가로 스크롤이 생기지 않는 폭 (큰 글씨 값 + 단위 + Hz 칸)
        left.setMinimumWidth(self.LEFT_MIN_W)
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setWidget(left)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_scroll.setMinimumWidth(
            self.LEFT_MIN_W + left_scroll.verticalScrollBar().sizeHint().width() + 2 * left_scroll.frameWidth()
        )
        self.left_widget = left
        self.left_scroll = left_scroll

        # 오른쪽: 실시간 그래프 + 아래 이벤트 로그
        self.plot = LivePlotPanel(ctl, window_s)
        self.log = LogPanel()
        right = QSplitter(Qt.Vertical)
        right.addWidget(self.plot)
        right.addWidget(self.log)
        right.setStretchFactor(0, 1)
        right.setStretchFactor(1, 0)
        right.setChildrenCollapsible(False)
        self.right_splitter = right
        split = QSplitter(Qt.Horizontal)
        split.addWidget(left_scroll)
        split.addWidget(right)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setChildrenCollapsible(False)
        self.setCentralWidget(split)
        self.splitter = split

        self.sb = QLabel("")
        self.statusBar().addPermanentWidget(self.sb)

        # 시그널
        self.conn.connectRequested.connect(self._connect)
        self.conn.disconnectRequested.connect(self._disconnect)
        self.conn.unit.currentIndexChanged.connect(self._unit_changed)
        self.lang_box.languageChosen.connect(self._language_selected)
        self.record.toggleRequested.connect(self.toggle_recording)
        self.record.startRequested.connect(self.start_recording)
        for key, slot in ((START_KEY, self.start_recording), (STOP_KEY, self.stop_recording)):
            QShortcut(QKeySequence(key), self, activated=slot)
        self.record.changeDirRequested.connect(self._change_dir)
        self.record.btn_open_dir.clicked.connect(lambda: open_folder(self.ctl.record_dir))
        self.last.btn_view.clicked.connect(self._open_in_viewer)
        ctl.connectedChanged.connect(self._on_connected_changed)
        ctl.recordingChanged.connect(self._on_recording_changed)
        ctl.eventsArrived.connect(self.log.add_events)
        self.conn.set_connected(ctl.connected)

        # 화면 갱신 타이머 (수신과 무관)
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        LoggerWindow.current = self
        if restore:
            self._restore()
        self._tick()

    # ------------------------------------------------------------ 연결
    def _connect(self, ps: PortSettings) -> None:
        self.ctl.unit = self.conn.unit.currentData()
        if self.ctl.connect_port(ps):
            self.statusBar().showMessage(tr("{port} 연결됨", port=ps.port), 3000)
        else:
            self.statusBar().showMessage(tr("{port} 를 열 수 없습니다. 이벤트 로그를 보세요.", port=ps.port), 6000)

    def _disconnect(self) -> None:
        if self.ctl.recorder.active:
            if not ask_yes_no(self, tr("연결 해제"), tr("기록 중입니다.\n기록을 종료(저장)하고 연결을 끊을까요?")):
                return
        self.ctl.disconnect_port()

    def _on_connected_changed(self, on: bool) -> None:
        self.conn.set_connected(on)
        self._tick()

    def _unit_changed(self, _i: int) -> None:
        self.ctl.unit = self.conn.unit.currentData()
        self.plot.set_unit(self.ctl.unit)

    # ------------------------------------------------------------ 기록
    def toggle_recording(self) -> None:
        if self.ctl.recorder.active:
            self.stop_recording()
        else:
            self.start_recording()

    def start_recording(self) -> None:
        """기록 시작 (버튼, 접미사 칸 Enter, START_KEY). 이미 기록 중이면 아무것도 하지 않는다."""
        ctl = self.ctl
        if ctl.recorder.active:
            return
        if not ctl.connected:
            self.statusBar().showMessage(tr("장비에 연결하면 기록할 수 있습니다."), 3000)
            return
        try:
            path = ctl.start_recording(self.record.suffix.text())
        except OSError as e:
            ctl.events.error(tr("기록 시작 실패: {e}", e=e))
            show_message(
                self, tr("기록 시작 실패"), tr("파일을 만들 수 없습니다.\n{path}\n\n{e}", path=ctl.record_dir, e=e), error=True
            )
            return
        self.statusBar().showMessage(tr("기록 시작: {name}", name=path.name), 3000)

    def stop_recording(self) -> None:
        """기록 종료 (버튼, STOP_KEY). 기록 중이 아니면 아무것도 하지 않는다."""
        if self.ctl.recorder.active:
            self.ctl.stop_recording()

    def _on_recording_changed(self, on: bool) -> None:
        self.record.update_preview(self.ctl.recorder.path if on else None)
        self.conn.unit.setEnabled(not on)  # CSV 열 이름이 기록 시작 때 정해지므로
        if not on:
            self.last.show_summary(self.ctl.last_summary)
        self._tick()

    def _change_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, tr("저장 폴더 선택"), str(self.ctl.record_dir))
        if d:
            self.ctl.record_dir = Path(d)
            self.record.set_dir(self.ctl.record_dir)
            self.ctl.events.info(tr("저장 폴더: {path}", path=self.ctl.record_dir))

    def _open_in_viewer(self) -> None:
        path = self.last.path
        if path is None:
            return
        prog, args = viewer_command(path)
        if not Path(prog).exists():
            show_message(self, tr("뷰어로 열기"), tr("데이터 뷰어 프로그램이 없습니다:\n{path}", path=prog))
            return
        res = QProcess.startDetached(prog, args, str(APP_DIR))
        ok = res[0] if isinstance(res, tuple) else bool(res)
        if not ok:
            show_message(self, tr("뷰어로 열기"), tr("데이터 뷰어를 실행하지 못했습니다:\n{path}", path=prog))

    # ------------------------------------------------------------ 주기 갱신
    def _tick(self) -> None:
        ctl = self.ctl
        self.conn.set_link(*ctl.link_state())
        self.current_panel.update_values(ctl)
        self.record.update_state(ctl)
        self.plot.refresh()
        if ctl.connected and ctl.port is not None:
            text = ctl.port.describe()
        else:
            text = tr("연결 안 됨")
        text += "   |   " + tr("저장 폴더 {path}", path=ctl.record_dir)
        if text != self.sb.text():
            self.sb.setText(text)

    # ------------------------------------------------------------ 언어
    def _language_selected(self, lang: str) -> None:
        set_language(lang)
        if self.persist_settings:
            self.settings.setValue("language", lang)
        # 콤보박스 시그널 처리가 끝난 뒤에 창을 바꿔 끼운다
        QTimer.singleShot(0, self._rebuild)

    def _rebuild(self) -> None:
        """현재 언어로 창을 새로 만들고 상태를 넘긴다. 장비 연결과 기록은 LoggerController 에 있으므로 끊기지 않는다."""
        new = LoggerWindow(self.ctl, self.plot.window_s(), restore=False)
        new.persist_settings = self.persist_settings
        new._take_state_from(self)
        new.show()
        self._replaced = True
        self.close()
        self.deleteLater()
        self.ctl.events.info(tr("화면 언어: {name}", name=LANGUAGES[get_language()]))

    def _take_state_from(self, old: LoggerWindow) -> None:
        if old.isMaximized():
            self.setGeometry(old.normalGeometry())
            self.setWindowState(self.windowState() | Qt.WindowMaximized)
        else:
            self.setGeometry(old.geometry())
        self.splitter.restoreState(old.splitter.saveState())
        self.right_splitter.restoreState(old.right_splitter.saveState())
        c, o = self.conn, old.conn
        c.parity, c.databits, c.stopbits = o.parity, o.databits, o.stopbits
        c.select_port(o.port.currentData())
        c.baud.setCurrentIndex(o.baud.currentIndex())
        c.unit.setCurrentIndex(o.unit.currentIndex())
        c.set_connected(self.ctl.connected)
        c.unit.setEnabled(not self.ctl.recorder.active)
        self.record.suffix.setText(old.record.suffix.text())
        self.record.update_preview(self.ctl.recorder.path if self.ctl.recorder.active else None)
        self.last.show_summary(self.ctl.last_summary)
        self.plot.take_state_from(old.plot)
        self.log.autoscroll.setChecked(old.log.autoscroll.isChecked())
        self.log.add_events(self.ctl.events.since(0))
        self._tick()

    # ------------------------------------------------------------ 창 크기 / 설정
    def _apply_default_geometry(self) -> None:
        scr = QGuiApplication.primaryScreen().availableGeometry()
        left_w = self.left_scroll.minimumWidth()
        w = min(max(1280, self.toolbar.sizeHint().width() + 8), scr.width() - 20)
        h = min(820, scr.height() - 40)
        self.resize(w, h)
        self.move(scr.left() + (scr.width() - w) // 2, scr.top() + max(0, (scr.height() - h - 40) // 2))
        self.splitter.setSizes([left_w, max(400, w - left_w)])
        self.right_splitter.setSizes([max(300, h - self.LOG_HEIGHT), self.LOG_HEIGHT])

    def _restore(self) -> None:
        st = self.settings
        same_layout = str(st.value("logger/layout_version", "")) == str(self.LAYOUT_VERSION)
        g = st.value("logger/geometry") if same_layout else None
        if g is not None and self.restoreGeometry(g):
            for key, sp in (("logger/splitter", self.splitter), ("logger/rightSplitter", self.right_splitter)):
                v = st.value(key)
                if v is not None:
                    sp.restoreState(v)
        else:
            self._apply_default_geometry()
        port = st.value("logger/port")
        if port:
            self.conn.select_port(str(port))
        try:  # 저장값이 깨져 있어도 창은 떠야 한다
            baud = st.value("logger/baud")
            if baud:
                i = self.conn.baud.findData(int(baud))
                if i >= 0:
                    self.conn.baud.setCurrentIndex(i)
        except (TypeError, ValueError):
            pass
        suffix = st.value("logger/suffix")
        if suffix:
            self.record.suffix.setText(str(suffix))

    def _save(self) -> None:
        st = self.settings
        st.setValue("logger/layout_version", self.LAYOUT_VERSION)
        st.setValue("logger/geometry", self.saveGeometry())
        st.setValue("logger/splitter", self.splitter.saveState())
        st.setValue("logger/rightSplitter", self.right_splitter.saveState())
        port = self.conn.port.currentData()
        if port and port != SIM_PORT:
            st.setValue("logger/port", port)
        st.setValue("logger/baud", self.conn.baud.currentData())
        st.setValue("logger/unit", self.conn.unit.currentData())
        st.setValue("logger/suffix", self.record.suffix.text())
        st.setValue("logger/window", self.plot.window_s())
        # 기본 폴더(프로그램 옆 data)이면 빈칸으로 저장해서 프로그램 폴더를 옮겨도 따라가게
        d = self.ctl.record_dir
        st.setValue("logger/dir", "" if d.resolve() == DEFAULT_DATA_DIR.resolve() else str(d))

    def closeEvent(self, ev) -> None:
        if self._replaced:  # 언어 변경으로 새 창에 자리를 넘김: 저장/종료 처리 없이 닫기만
            self._timer.stop()
            ev.accept()
            return
        if self.ctl.recorder.active:
            if not ask_yes_no(self, tr("종료"), tr("기록 중입니다.\n기록을 종료(저장)하고 프로그램을 닫을까요?")):
                ev.ignore()
                return
        if self.persist_settings:
            try:
                self._save()
            except Exception:
                log.exception("settings save failed")
        self._timer.stop()
        self.ctl.shutdown()
        ev.accept()


# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ha130tr_logger", description="HA-130TR 시리얼 데이터 CSV 로거 (창)")
    ap.add_argument("--port", help="시작하면서 연결할 포트 (예: COM4)")
    ap.add_argument("--baud", type=int, choices=BAUDS, help="장비 F-10 설정과 같게 (기본 9600)")
    ap.add_argument("--parity", choices=PARITY.keys(), default="N")
    ap.add_argument("--databits", type=int, choices=[7, 8], default=8)
    ap.add_argument("--stopbits", type=int, choices=[1, 2], default=1)
    ap.add_argument("--unit", choices=UNITS, help=f"토크 단위. 장비 F-13 설정과 맞출 것 (기본: 마지막으로 고른 단위, 처음에는 {DEFAULT_UNIT})")
    ap.add_argument("--outdir", help="저장 폴더 (기본: 마지막으로 고른 폴더, 처음에는 프로그램 옆 data)")
    ap.add_argument("--suffix", help="파일 이름 접미사 입력 칸 초기값")
    ap.add_argument("--window", type=float, help="그래프 표시 구간 초기값 (초, 기본 30)")
    ap.add_argument("--sim", action="store_true", help="가상 장비(SIM)로 바로 연결 (장비 없이 연습). SIM 은 포트 목록 맨 끝에 항상 있음")
    ap.add_argument("--no-plot", action="store_true", help="창 없이 바로 기록 (콘솔 기록 모드, Ctrl+C 로 종료)")
    ap.add_argument("--list", action="store_true", help="사용 가능한 시리얼 포트 출력")
    ap.add_argument("--raw", action="store_true", help="원본 수신 줄 출력 (콘솔 기록 모드)")
    ap.add_argument("--lang", choices=["ko", "en"], help="화면 언어 (기본: 마지막으로 고른 언어)")
    ap.add_argument("--quit-after", type=float, default=0.0, help="N 초 후 자동 종료 (동작 확인용)")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    log_path = setup_logging("logger.log")
    app = create_app("HA130TR.Logger", args.lang)
    st = app_settings()

    unit = args.unit or str(st.value("logger/unit", DEFAULT_UNIT))
    outdir = args.outdir or str(st.value("logger/dir", "") or "") or str(DEFAULT_DATA_DIR)
    try:
        window_s = float(args.window or st.value("logger/window", 30) or 30)
    except (TypeError, ValueError):
        window_s = 30.0
    window_s = min(max(window_s, WINDOWS_S[0]), WINDOWS_S[-1])

    ctl = LoggerController(unit, outdir)
    install_excepthook(log, ctl.events, log_path)
    win = LoggerWindow(ctl, window_s=window_s)
    win.conn.parity, win.conn.databits, win.conn.stopbits = args.parity, args.databits, args.stopbits
    if args.suffix is not None:
        win.record.suffix.setText(args.suffix)
    if args.baud:
        win.conn.baud.setCurrentIndex(win.conn.baud.findData(args.baud))
    ctl.events.info(tr("프로그램 시작 (v{ver}). 포트를 고르고 [연결] 을 누르세요. 장비 없이 연습하려면 SIM 을 고르세요.", ver=__version__))
    if args.quit_after > 0:
        win.persist_settings = False  # 시험 실행이 사용자 설정을 덮어쓰지 않도록
    win.show()

    if args.sim:
        win.conn.select_port(SIM_PORT)
        win.conn._toggle()
    elif args.port:
        if win.conn.select_port(args.port):
            win.conn._toggle()
        else:
            # 목록에 없는 포트: 다른 포트에 붙지 않도록 연결하지 않는다
            ctl.events.error(tr("포트 {port} 가 목록에 없습니다. 연결하지 않았습니다.", port=args.port))
    if args.quit_after > 0:
        QTimer.singleShot(int(args.quit_after * 1000), lambda: LoggerWindow.current and LoggerWindow.current.close())
    rc = app.exec()
    ctl.shutdown()
    log.info("logger exit (rc=%s)", rc)
    return rc
