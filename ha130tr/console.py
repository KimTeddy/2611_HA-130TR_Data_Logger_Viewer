"""콘솔 프로그램 도우미 (exe 를 더블클릭해 실행한 경우 대비)."""

from __future__ import annotations

import sys

from .i18n import tr


def owns_console() -> bool:
    """이 프로세스 혼자 콘솔을 쓰면 True (exe 를 더블클릭한 경우: 끝나면 창이 바로 닫힘)."""
    try:
        import ctypes

        return ctypes.windll.kernel32.GetConsoleProcessList((ctypes.c_ulong * 4)(), 4) == 1
    except Exception:
        return False


def pause_if_own_console() -> None:
    """창이 닫히기 전에 메시지를 읽을 수 있게 Enter 를 기다림 (명령 프롬프트에서 실행하면 그냥 끝남)."""
    if owns_console():
        try:
            input(tr("\nEnter 를 누르면 창을 닫습니다..."))
        except (EOFError, KeyboardInterrupt):
            pass


def ask_port() -> str | None:
    """포트를 못 열었을 때 다른 포트를 입력받음. 빈 입력이나 입력 불가(리다이렉트)면 None."""
    if not sys.stdin or not sys.stdin.isatty():
        return None
    try:
        s = input(tr("다른 포트를 입력하세요 (예: COM5 또는 5, 그냥 Enter = 종료): ")).strip()
    except (EOFError, KeyboardInterrupt):
        return None
    if not s:
        return None
    return f"COM{s}" if s.isdigit() else s


def safe_console_output() -> None:
    """출력을 파일로 돌렸을 때 그 인코딩(cp949 등)에 없는 글자가 있어도 멈추지 않게 (그 글자만 '?')."""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass
