"""HA130TR-LoggerCLI.exe 진입점: 콘솔 기록 모드 (창 없이 시작하자마자 기록, Ctrl+C 로 저장 후 종료)."""

import sys

from ha130tr.cli import main
from ha130tr.console import pause_if_own_console

if __name__ == "__main__":
    try:
        rc = main(prog="HA130TR-LoggerCLI")
    except SystemExit as e:  # argparse (--help, --version, 잘못된 옵션)
        rc = e.code if isinstance(e.code, int) else 0
    finally:
        pause_if_own_console()
    sys.exit(rc)
