"""창 프로그램 공통 시작 코드: 로그 파일, QApplication, 언어, 처리되지 않은 예외."""

from __future__ import annotations

import logging
import logging.handlers
import sys
import threading
import traceback

from PySide6.QtCore import QSettings
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from .. import APP_DIR
from ..i18n import set_language, tr

# 설정 저장 위치: 레지스트리 HKCU\Software\HA130TR\DataLoggerViewer (로거와 뷰어가 언어 설정을 같이 씀)
SETTINGS_ORG = "HA130TR"
SETTINGS_APP = "DataLoggerViewer"


def app_settings() -> QSettings:
    return QSettings(SETTINGS_ORG, SETTINGS_APP)


def setup_logging(filename: str) -> str | None:
    """프로그램 옆 logs\\ 에 로그 파일 (쓸 수 없는 폴더면 파일 없이)."""
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    path = None
    try:
        d = APP_DIR / "logs"
        d.mkdir(exist_ok=True)
        path = d / filename
        fh = logging.handlers.RotatingFileHandler(path, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(threadName)s] %(message)s"))
        root.addHandler(fh)
    except OSError:
        path = None
    if sys.stderr is not None:  # exe(창 프로그램)에는 stderr 가 없음
        ch = logging.StreamHandler()
        ch.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
        root.addHandler(ch)
    return str(path) if path else None


def create_app(app_id: str, lang: str | None) -> QApplication:
    """QApplication 을 만들고 화면 언어를 정한다 (lang 이 없으면 마지막으로 고른 언어, 처음에는 한국어)."""
    from .icon import app_icon

    if sys.platform == "win32":
        # python.exe 로 실행해도 작업 표시줄에 파이썬 대신 이 프로그램 아이콘이 나오도록 (창을 만들기 전에)
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            pass
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setWindowIcon(app_icon())
    if sys.platform == "win32":
        app.setFont(QFont("Malgun Gothic", 9))
    set_language(lang or str(app_settings().value("language", "ko")))
    return app


def install_excepthook(log: logging.Logger, events=None, log_path: str | None = None) -> None:
    """처리되지 않은 예외는 로그로 남기고 프로그램은 계속 실행 (수신 스레드는 영향 없음)."""

    def excepthook(exc_type, exc, tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        log.error("unhandled exception:\n%s", "".join(traceback.format_exception(exc_type, exc, tb)))
        if events is not None:
            try:
                events.error(tr("프로그램 오류 (계속 동작합니다): {exc!r} — 자세한 내용 {path}", exc=exc, path=log_path or "-"))
            except Exception:
                pass

    def thread_excepthook(a):
        excepthook(a.exc_type, a.exc_value, a.exc_traceback)

    sys.excepthook = excepthook
    threading.excepthook = thread_excepthook
