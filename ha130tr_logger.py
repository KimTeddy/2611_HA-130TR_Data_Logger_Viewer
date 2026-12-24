r"""
HA-130TR RS232 -> USB Serial -> CSV 로거 (실시간 그래프 + [기록 시작] / [기록 종료])

    python ha130tr_logger.py                        # 창: 포트를 고르고 [연결]
    python ha130tr_logger.py --port COM4            # 시작하면서 COM4 에 연결
    python ha130tr_logger.py --sim                  # 가상 장비로 연습 (장비 없이)
    python ha130tr_logger.py --no-plot --suffix A   # 창 없이 바로 기록 (Ctrl+C 로 종료)
    python ha130tr_logger.py --list                 # 포트 목록

창: ha130tr/gui/logger_window.py, 콘솔 기록 모드: ha130tr/cli.py, 수신/기록: ha130tr/receiver.py, recorder.py
"""
import sys


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--no-plot" in argv or "--list" in argv:
        if getattr(sys, "frozen", False) and sys.stdout is None:
            # 창 exe 에는 콘솔이 없어 보이지 않게 기록만 계속되므로 막는다
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                None,
                "콘솔 기록 모드(--no-plot, --list)는 HA130TR-LoggerCLI.exe 로 실행하세요.\n\n"
                "Use HA130TR-LoggerCLI.exe for the console recording mode (--no-plot, --list).",
                "HA-130TR",
                0x30,
            )
            return 2
        from ha130tr.cli import main as cli_main

        return cli_main(argv, prog="ha130tr_logger")
    from ha130tr.gui.logger_window import main as gui_main

    return gui_main(argv)


if __name__ == "__main__":
    sys.exit(main())
