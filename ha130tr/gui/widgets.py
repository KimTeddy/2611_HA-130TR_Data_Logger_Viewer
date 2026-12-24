"""공용 위젯/도우미."""

from __future__ import annotations

import html
import time
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..i18n import LANGUAGES, get_language, tr

MONO = QFont("Consolas")
MONO.setStyleHint(QFont.Monospace)

# 밝은/어두운(Windows 다크 모드) 테마 모두에서 읽히는 보조 글자색
MUTED = "#8a8a8a"
REC = "#c62828"  # 기록 중 (빨강)
TORQUE_COLOR = "#2a78d6"
RPM_COLOR = "#eb6834"
SERIES_COLORS = [TORQUE_COLOR, RPM_COLOR, "#1baf7a", "#6250d6"]
LEFT_AXIS_WIDTH = 64  # 그래프마다 왼쪽 축 폭이 다르면 위아래 그래프의 시간축이 어긋나므로 고정 폭 사용


class Led(QWidget):
    COLORS = {
        "off": QColor("#9e9e9e"),
        "green": QColor("#2e7d32"),
        "yellow": QColor("#f9a825"),
        "red": QColor("#c62828"),
    }

    def __init__(self, size: int = 14, parent=None):
        super().__init__(parent)
        self._color = self.COLORS["off"]
        self.setFixedSize(size, size)

    def set_state(self, name: str) -> None:
        c = self.COLORS.get(name, self.COLORS["off"])
        if c != self._color:
            self._color = c
            self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(self._color)
        p.setPen(self._color.darker(140))
        r = min(self.width(), self.height()) - 2
        p.drawEllipse(1, 1, r, r)


class ValueLabel(QLabel):
    """고정폭 값 표시 라벨 (텍스트가 바뀔 때만 갱신)."""

    def __init__(self, text: str = "-", min_chars: int = 10, big: bool = False, parent=None):
        super().__init__(text, parent)
        f = QFont(MONO)
        if big:
            f.setPointSize(f.pointSize() + 9)
            f.setBold(True)
        self.setFont(f)
        self.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.setMinimumWidth(self.fontMetrics().horizontalAdvance("0") * min_chars)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self._stale = False

    def set(self, text: str, stale: bool = False) -> None:
        text = text.strip()
        if text != self.text():
            self.setText(text)
        if stale != self._stale:
            self._stale = stale
            self.setStyleSheet(f"color:{MUTED}" if stale else "")


class ElidedLabel(QLabel):
    """한 줄 고정 라벨. 폭을 넘는 글은 '…' 로 줄이고 전체 글은 툴팁으로 (높이가 변하지 않음)."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setMinimumWidth(20)
        self.set_full_text(text)

    def set_full_text(self, text: str) -> None:
        if text == self._full and self.text():
            return
        self._full = text
        self.setToolTip(text)
        self._elide()

    def full_text(self) -> str:
        return self._full

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._elide()

    def _elide(self) -> None:
        w = max(10, self.contentsRect().width())
        mode = Qt.ElideMiddle if ("\\" in self._full or "/" in self._full) else Qt.ElideRight  # 경로는 가운데를 줄임
        t = self.fontMetrics().elidedText(self._full, mode, w)
        if t != self.text():
            self.setText(t)


def bold_label(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setStyleSheet("font-weight:bold")
    return lab


def muted_label(text: str = "", wrap: bool = False) -> QLabel:
    lab = QLabel(text)
    lab.setStyleSheet(f"color:{MUTED}")
    lab.setWordWrap(wrap)
    return lab


def rec_button_style(recording: bool) -> str:
    if recording:
        return (
            f"QPushButton{{background:{REC};color:white;font-weight:bold;font-size:11pt;padding:8px 12px;border-radius:4px}}"
            "QPushButton:pressed{background:#8e0000}"
        )
    return "QPushButton{font-weight:bold;font-size:11pt;padding:8px 12px}"


def fmt_elapsed(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def ask_yes_no(parent, title: str, text: str) -> bool:
    """예/아니요 확인 (버튼 글자도 화면 언어로; 기본은 아니요)."""
    box = QMessageBox(QMessageBox.Question, title, text, QMessageBox.NoButton, parent)
    yes = box.addButton(tr("예"), QMessageBox.YesRole)
    no = box.addButton(tr("아니요"), QMessageBox.NoRole)
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    box.exec()
    return box.clickedButton() is yes


def show_message(parent, title: str, text: str, error: bool = False) -> None:
    """경고/오류 알림 (확인 버튼 글자도 화면 언어로)."""
    box = QMessageBox(QMessageBox.Critical if error else QMessageBox.Warning, title, text, QMessageBox.NoButton, parent)
    box.addButton(tr("확인"), QMessageBox.AcceptRole)
    box.exec()


def open_folder(path) -> bool:
    """탐색기로 폴더 열기 (없으면 만든다)."""
    p = Path(path)
    try:
        p.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))


class LanguageBox(QWidget):
    """🌐 + 언어 선택 (언어 이름은 각 언어로 표시)."""

    languageChosen = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)
        self.icon = QLabel("🌐")
        self.combo = QComboBox()
        for code, name in LANGUAGES.items():
            self.combo.addItem(name, code)
        self.combo.setCurrentIndex(max(0, self.combo.findData(get_language())))
        for w in (self.icon, self.combo):
            w.setToolTip(tr("화면 언어"))
        lay.addWidget(self.icon)
        lay.addWidget(self.combo)
        self.combo.currentIndexChanged.connect(self._changed)

    def _changed(self, _i: int) -> None:
        code = self.combo.currentData()
        if code != get_language():
            self.languageChosen.emit(code)


# INFO 는 테마 기본 글자색(밝은/어두운 테마 모두 대응), 경고/오류만 색 지정
LOG_COLORS = {"INFO": None, "WARN": "#fb8c00", "ERROR": "#e53935"}


class LogPanel(QWidget):
    """이벤트 로그 칸."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(2)
        row = QHBoxLayout()
        row.addWidget(bold_label(tr("이벤트 로그")))
        row.addStretch(1)
        self.autoscroll = QCheckBox(tr("자동 스크롤"))
        self.autoscroll.setChecked(True)
        row.addWidget(self.autoscroll)
        self.btn_clear = QPushButton(tr("지우기"))
        row.addWidget(self.btn_clear)
        lay.addLayout(row)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(5000)
        self.btn_clear.clicked.connect(self.text.clear)
        lay.addWidget(self.text, 1)

    def add_events(self, events) -> None:
        sb = self.text.verticalScrollBar()
        for e in events:
            ts = time.strftime("%H:%M:%S", time.localtime(e.wall_time)) + f".{int(e.wall_time * 1000) % 1000:03d}"
            color = LOG_COLORS.get(e.level)
            style = f' style="color:{color}"' if color else ""
            self.text.appendHtml(
                f'<span style="color:{MUTED}">{ts}</span> '
                f"<span{style}>[{e.level}] {html.escape(e.message)}</span>"
            )
        if self.autoscroll.isChecked():
            sb.setValue(sb.maximum())
