"""README 화면 캡처 생성: docs/images/ko/*.png (한국어 화면), docs/images/en/*.png (영어 화면)

    .venv-build\\Scripts\\python -m tools.make_screenshots

가상 장비(SIM)에 연결해 기록하면서 실제 로거 창을 찍고, 그 기록과 예제 CSV 로 뷰어 창을 찍은 뒤 설명할 곳에 번호를 그린다.
그림의 번호와 README 본문의 ①②… 설명이 짝이다. 화면 배치를 바꾸면 이 명령을 다시 실행하고 결과 파일을 커밋한다.

- 창은 화면에 띄우지 않고 그린다 (모니터 크기와 무관한 고정 크기, 작업 중인 화면을 가리지 않음).
- 모니터 배율(125% 등)을 상쇄해 100% 크기로, 밝은 테마로 저장한다.
- 사용자 설정(레지스트리)은 읽지도 쓰지도 않는다.
- 이 PC 의 경로가 찍히지 않도록 저장 폴더는 예시 경로로, 가상 장비 포트는 COM4 로 바꿔 보여 준다.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES_DIR = os.path.join(ROOT, "docs", "images")  # 아래에 언어별 폴더
LANGS = ("ko", "en")
SAMPLE_CSV = os.path.join(ROOT, "data", "HA130TR_20261116_181509.csv")

WIN_W, WIN_H = 1440, 860  # 캡처용 창 크기 (px)
LOG_H = 150  # 로거 오른쪽 아래 이벤트 로그 높이
ACCENT = "#7048e8"  # 번호 색: 화면에 쓰는 빨강·파랑·초록·주황과 겹치지 않는 보라
R = 11  # 번호 원 반지름
GROUP = 3  # 그룹 상자는 테두리를 바깥으로 띄워 제목 글자를 가리지 않게
EXAMPLE_DATA_DIR = r"C:\HA130TR\data"  # exe 를 C:\HA130TR 에 풀었을 때
EXAMPLE_PORT = "COM4"
EXAMPLE_PORT_LABEL = "COM4 — USB Serial Port (COM4)"


@dataclass
class Mark:
    n: int
    rect: object  # QRectF (찍은 위젯 기준 좌표)
    anchor: str = "r"  # 번호 위치. t/b/l/r = 그 변 바깥, tl/tr/bl/br = 그 모서리에 걸침
    grow: float = 2  # 테두리를 대상보다 이만큼 크게 (음수면 안쪽)
    dx: float = 0
    dy: float = 0


# ---------------------------------------------------------------------------
# 도우미


def wait(ms: int) -> None:
    """이벤트 루프를 돌리며 기다린다 (그동안 타이머·시그널·그래프 갱신이 동작)."""
    from PySide6.QtCore import QEventLoop, QTimer

    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_until(pred, timeout_ms: int = 8000) -> bool:
    end = time.perf_counter() + timeout_ms / 1000
    while time.perf_counter() < end:
        if pred():
            return True
        wait(20)
    return pred()


def rect_of(w, root):
    from PySide6.QtCore import QPoint, QRectF

    p = w.mapTo(root, QPoint(0, 0))
    return QRectF(p.x(), p.y(), w.width(), w.height())


def text_rect(label, root):
    """라벨에서 글자가 있는 부분만 (최소 폭 때문에 남는 빈칸 제외)."""
    r = rect_of(label, root)
    r.setWidth(label.fontMetrics().horizontalAdvance(label.text()) + 2)
    return r


def union(root, *widgets):
    r = rect_of(widgets[0], root)
    for w in widgets[1:]:
        r = r.united(rect_of(w, root))
    return r


def _badge_center(m: Mark):
    from PySide6.QtCore import QPointF

    r = m.rect.adjusted(-m.grow, -m.grow, m.grow, m.grow)
    d = R + 5
    cx, cy = r.center().x(), r.center().y()
    x, y = {
        "tl": (r.left(), r.top()),
        "tr": (r.right(), r.top()),
        "bl": (r.left(), r.bottom()),
        "br": (r.right(), r.bottom()),
        "t": (cx, r.top() - d),
        "b": (cx, r.bottom() + d),
        "l": (r.left() - d, cy),
        "r": (r.right() + d, cy),
    }[m.anchor]
    return QPointF(x + m.dx, y + m.dy)


def annotate(pm, marks: list[Mark], pad: int = 6):
    """대상마다 테두리와 번호를 그린다. 번호가 그림 밖으로 나가면 그만큼 흰 여백을 붙인다."""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap

    dpr = pm.devicePixelRatio()
    w, h = pm.width() / dpr, pm.height() / dpr
    centers = [_badge_center(m) for m in marks]
    ml = math.ceil(max([0.0] + [R + pad - c.x() for c in centers]))
    mt = math.ceil(max([0.0] + [R + pad - c.y() for c in centers]))
    mr = math.ceil(max([0.0] + [c.x() + R + pad - w for c in centers]))
    mb = math.ceil(max([0.0] + [c.y() + R + pad - h for c in centers]))
    out = QPixmap(round((w + ml + mr) * dpr), round((h + mt + mb) * dpr))
    out.setDevicePixelRatio(dpr)
    out.fill(Qt.white)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    p.drawPixmap(QPointF(ml, mt), pm)
    p.translate(ml, mt)
    color = QColor(ACCENT)
    p.setPen(QPen(color, 2))
    p.setBrush(Qt.NoBrush)
    for m in marks:
        p.drawRoundedRect(m.rect.adjusted(-m.grow, -m.grow, m.grow, m.grow), 4, 4)
    font = QFont("Segoe UI")
    font.setPixelSize(13)
    font.setBold(True)
    p.setFont(font)
    for m, c in zip(marks, centers):
        p.setPen(QPen(Qt.white, 2))
        p.setBrush(color)
        p.drawEllipse(c, R, R)
        p.setPen(Qt.white)
        p.drawText(QRectF(c.x() - R, c.y() - R, 2 * R, 2 * R), Qt.AlignCenter, str(m.n))
    p.end()
    return out


def save(pm, path: str) -> None:
    pm.save(path, "PNG", 0)  # 0 = 가장 높은 압축
    dpr = pm.devicePixelRatio()
    print(
        f"{os.path.relpath(path, ROOT)}  {round(pm.width() / dpr)}x{round(pm.height() / dpr)}  "
        f"{os.path.getsize(path) / 1024:.0f} KB"
    )


def no_dialogs() -> None:
    """확인 창이 뜨면 스크립트가 멈춘 채 기다리게 되므로, 뜨는 즉시 실패로 끝낸다."""
    from PySide6.QtWidgets import QMessageBox

    def fail(*a, **_k):
        raise RuntimeError(f"unexpected dialog: {a[1:3]}")

    for name in ("information", "warning", "question", "critical"):
        setattr(QMessageBox, name, staticmethod(fail))


# ---------------------------------------------------------------------------
# 로거


def shoot_logger(lang: str, csv_dir: str):
    """가상 장비로 기록 1회를 마치고 2회째를 기록하는 중인 로거 창. csv_dir 에 기록 파일이 남는다."""
    from PySide6.QtCore import Qt

    from ha130tr.events import Event
    from ha130tr.gui import logger_window as lw
    from ha130tr.i18n import set_language, tr
    from ha130tr.receiver import DEFAULT_UNIT, SIM_PORT

    set_language(lang)
    ctl = lw.LoggerController(DEFAULT_UNIT, csv_dir)
    win = lw.LoggerWindow(ctl, window_s=30, restore=False)
    win.persist_settings = False  # 닫을 때 설정을 쓰지 않음
    win.setAttribute(Qt.WA_DontShowOnScreen, True)
    win.resize(WIN_W, WIN_H)
    left_w = win.left_scroll.minimumWidth()
    win.splitter.setSizes([left_w, WIN_W - left_w])
    win.right_splitter.setSizes([WIN_H - LOG_H, LOG_H])
    win.show()
    ctl.events.info(tr("프로그램 시작 (v{ver}). 포트를 고르고 [연결] 을 누르세요. 장비 없이 연습하려면 SIM 을 고르세요.", ver=lw.__version__))

    c = win.conn
    c.select_port(SIM_PORT)
    c.port.setItemText(c.port.currentIndex(), EXAMPLE_PORT_LABEL)
    c._toggle()
    if not wait_until(lambda: ctl.rx.cycles > 5):
        raise SystemExit("가상 장비에서 데이터가 오지 않습니다.")
    ctl.port.port = EXAMPLE_PORT  # 표시용 (가상 장비는 끊기지 않으므로 다시 열 일이 없음)
    win.record.suffix.setText("시험1" if lang == "ko" else "test1")
    wait(3000)
    win.toggle_recording()
    wait(6000)
    win.toggle_recording()
    wait(3000)
    win.toggle_recording()
    wait(12000)

    # 이 PC 의 경로 대신 예시 경로로
    ctl.record_dir = Path(EXAMPLE_DATA_DIR)
    win.record.set_dir(ctl.record_dir)
    win.last.name.setToolTip("")
    events = [
        # 포트 표기("SIM (9600, 8N1)")만 바꾼다 (시작 안내의 "SIM 을 고르세요" 는 그대로)
        Event(e.seq, e.wall_time, e.level, e.message.replace(csv_dir, EXAMPLE_DATA_DIR).replace(f"{SIM_PORT} (", f"{EXAMPLE_PORT} ("))
        for e in ctl.events.since(0)
    ]
    win.log.text.clear()
    win.log.add_events(events)
    win.statusBar().clearMessage()
    wait(300)

    shots = []
    cb = win.conn
    marks = [
        Mark(1, union(win, cb.port, cb.refresh), "t"),
        Mark(2, union(win, cb.baud, cb.unit), "t"),
        Mark(3, rect_of(cb.btn_connect, win), "t"),
        Mark(4, union(win, cb.led).united(text_rect(cb.link_text, win)), "t"),
        Mark(5, rect_of(win.lang_box, win), "t"),
        Mark(6, rect_of(win.current_panel, win), "l", grow=GROUP),
        Mark(7, rect_of(win.record, win), "l", grow=GROUP),
        Mark(8, rect_of(win.last, win), "l", grow=GROUP),
        Mark(9, union(win, win.plot.window, win.plot.btn_clear), "r"),
        Mark(10, union(win, win.plot.plots[0].pw, win.plot.plots[1].pw), "r", grow=-1),
        Mark(11, rect_of(win.log, win), "r", grow=-1),
        Mark(12, text_rect(win.sb, win), "l", grow=1),
    ]
    shots.append(("logger.png", win.grab(), marks))
    win.toggle_recording()
    win._replaced = True  # 닫기 확인 창 없이
    win.close()
    ctl.shutdown()
    return shots


# ---------------------------------------------------------------------------
# 뷰어


def shoot_viewer(lang: str, csv_dir: str):
    from PySide6.QtCore import QPointF, Qt

    from ha130tr.gui import viewer_window as vw
    from ha130tr.i18n import set_language

    set_language(lang)
    shutil.copy2(SAMPLE_CSV, csv_dir)
    win = vw.ViewerWindow(Path(csv_dir), restore=False)
    win.persist_settings = False
    win.show_errors = False
    win.setAttribute(Qt.WA_DontShowOnScreen, True)
    win.resize(WIN_W, WIN_H)
    win.splitter.setSizes([340, WIN_W - 340 - 350, 350])
    win.show()
    win.files.folder_label.set_full_text(EXAMPLE_DATA_DIR)
    win.load(str(Path(csv_dir) / os.path.basename(SAMPLE_CSV)))
    if not wait_until(lambda: win.data is not None):
        raise SystemExit("예제 CSV 를 열지 못했습니다.")
    win.files.folder_label.set_full_text(EXAMPLE_DATA_DIR)
    win._on_drag_select(30.0, 60.0, True)
    sp = win.plots[0]
    wait(300)
    pos = sp.vb.mapViewToScene(QPointF(78.0, 0))
    win._mouse_moved(sp, QPointF(pos.x(), sp.vb.sceneBoundingRect().center().y()))
    win.statusBar().clearMessage()
    wait(300)

    a = win.analysis
    marks = [
        Mark(1, rect_of(win.files, win), "l", grow=-1),
        Mark(2, union(win, win.btn_open, win.file_label).united(text_rect(win.info, win)), "t"),
        Mark(3, rect_of(win.lang_box, win), "t"),
        Mark(4, union(win, *[p.pw for p in win.plots]), "b", grow=-1),
        Mark(5, text_rect(sp.cursor_label, win), "l"),
        Mark(6, rect_of(a.general, win), "r"),
        Mark(7, rect_of(a.stats, win), "r"),
        Mark(8, union(win, a.btn_zoom, a.btn_restore), "r"),
        Mark(9, union(win, a.btn_copy, a.btn_export), "r"),
    ]
    shots = [("viewer.png", win.grab(), marks)]
    win._replaced = True
    win.close()
    return shots


def main() -> int:
    os.chdir(ROOT)
    sys.path.insert(0, ROOT)
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv[:1])
    dpr = app.primaryScreen().devicePixelRatio()
    if abs(dpr - 1.0) > 1e-3 and "QT_SCALE_FACTOR" not in os.environ:
        # 모니터 배율을 상쇄하는 값을 주고 다시 실행 (배율은 QApplication 을 만들 때 정해짐)
        env = dict(os.environ, QT_SCALE_FACTOR=f"{1.0 / dpr:.6f}")
        return subprocess.call([sys.executable, "-m", "tools.make_screenshots"], env=env, cwd=ROOT)
    from ha130tr.gui.app import create_app

    create_app("HA130TR.Screenshots", "ko")  # 앱과 같은 글꼴·스타일 (언어는 shoot_* 에서 정함)
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)  # Windows 다크 모드여도 밝은 화면으로
    no_dialogs()
    for lang in LANGS:
        out = os.path.join(IMAGES_DIR, lang)
        os.makedirs(out, exist_ok=True)
        csv_dir = tempfile.mkdtemp(prefix="ha130tr_shots_")
        try:
            shots = shoot_logger(lang, csv_dir) + shoot_viewer(lang, csv_dir)
            for name, pm, marks in shots:
                save(annotate(pm, marks) if marks else pm, os.path.join(out, name))
        finally:
            shutil.rmtree(csv_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
