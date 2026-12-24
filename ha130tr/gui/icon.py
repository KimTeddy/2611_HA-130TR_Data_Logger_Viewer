"""앱 아이콘: 어두운 둥근 사각형 + 눈금선 + 파란(토크)·주황(회전수) 파형.

코드로 그리므로 실행 중에는 파일 없이 창/작업 표시줄 아이콘을 만들고,
tools/make_icon.py 가 같은 그림으로 exe 용 assets/ha130tr.ico 를 만든다.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap

# Windows 가 배율(100~250%)과 위치(작업 표시줄, 탐색기, Alt+Tab)에 따라 골라 쓰는 크기
ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)

BG = "#1f2a37"
GRID = "#3a4757"
TORQUE = "#2a78d6"  # 그래프와 같은 색
RPM = "#eb6834"


def _wave(y0: float, amp: float, cycles: float, phase: float) -> QPainterPath:
    path = QPainterPath()
    for i in range(81):
        x = 150 + (1024 - 300) * i / 80
        y = y0 + amp * math.sin(cycles * i / 80 * 2 * math.pi + phase)
        if i == 0:
            path.moveTo(x, y)
        else:
            path.lineTo(x, y)
    return path


def draw_icon(size: int) -> QImage:
    """size×size 아이콘 (투명 배경, 1024 기준 좌표로 그림)."""
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 1024.0, size / 1024.0)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(BG))
    p.drawRoundedRect(QRectF(40, 40, 944, 944), 190, 190)
    pen = QPen(QColor(GRID), 14)
    p.setPen(pen)
    for y in (330, 512, 694):
        p.drawLine(QPointF(150, y), QPointF(874, y))
    p.setBrush(Qt.NoBrush)
    for color, wave in ((TORQUE, _wave(400, 120, 1.5, 0.0)), (RPM, _wave(640, 90, 1.0, 1.2))):
        pen = QPen(QColor(color), 64)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPath(wave)
    p.end()
    return img


def app_icon() -> QIcon:
    icon = QIcon()
    for s in ICON_SIZES:
        icon.addPixmap(QPixmap.fromImage(draw_icon(s)))
    return icon
