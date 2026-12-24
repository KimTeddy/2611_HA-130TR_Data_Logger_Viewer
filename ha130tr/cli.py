"""콘솔 기록 모드: 창 없이 시작하자마자 CSV 기록, Ctrl+C 로 저장 후 종료.

    python ha130tr_logger.py --no-plot --port COM4 --suffix 시험1
    HA130TR-LoggerCLI.exe --port COM4 --suffix 시험1
    python ha130tr_logger.py --list                 # 포트 목록
"""

from __future__ import annotations

import argparse
import sys
import threading
from datetime import datetime
from pathlib import Path

from . import DEFAULT_DATA_DIR, __version__
from .console import ask_port, safe_console_output
from .events import EventLog
from .i18n import set_language, tr
from .receiver import BAUDS, DEFAULT_UNIT, PARITY, SIM_PORT, UNITS, PortSettings, Receiver, list_ports, read_loop
from .recorder import Recorder, summary_lines, unique_path, value_columns


def build_parser(prog: str | None = None) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog=prog, description="HA-130TR 시리얼 데이터 CSV 로거 (콘솔 기록 모드)")
    ap.add_argument("--port", default="COM4")
    ap.add_argument("--sim", action="store_true", help="가상 장비(SIM)에서 기록 (장비 없이 시험, --port SIM 과 같음)")
    ap.add_argument("--baud", type=int, choices=BAUDS, default=9600, help="장비 F-10 설정과 같게 (기본 9600)")
    ap.add_argument("--parity", choices=PARITY.keys(), default="N")
    ap.add_argument("--databits", type=int, choices=[7, 8], default=8)
    ap.add_argument("--stopbits", type=int, choices=[1, 2], default=1)
    ap.add_argument("--unit", choices=UNITS, default=DEFAULT_UNIT, help=f"토크 단위. 장비 F-13 설정과 맞출 것 (기본 {DEFAULT_UNIT})")
    ap.add_argument("--outdir", default=str(DEFAULT_DATA_DIR), help="저장 폴더 (기본: 프로그램 옆 data)")
    ap.add_argument("--suffix", default="", help="파일 이름 접미사")
    ap.add_argument("--raw", action="store_true", help="원본 수신 줄 출력")
    ap.add_argument("--list", action="store_true", help="사용 가능한 시리얼 포트 출력")
    ap.add_argument("--lang", choices=["ko", "en"], default="ko", help="출력 언어 (기본 한국어)")
    ap.add_argument("--no-plot", action="store_true", help=argparse.SUPPRESS)  # ha130tr_logger.py 와 같은 옵션
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return ap


def main(argv=None, prog: str | None = None) -> int:
    safe_console_output()
    args = build_parser(prog).parse_args(argv)
    set_language(args.lang)

    if args.list:
        for dev, desc in list_ports():
            print(f"{dev}\t{desc}")
        return 0

    # 시작할 때 포트를 못 열면 다른 포트를 물어보고, 입력이 없으면 끝낸다 (설정 오류일 가능성이 높음)
    ps = PortSettings(SIM_PORT if args.sim else args.port, args.baud, args.parity, args.databits, args.stopbits)
    while True:
        try:
            ser = ps.open()
            break
        except Exception as e:  # SerialException, OSError, ValueError (잘못된 포트 이름)
            print(tr("[오류] {port} 를 열 수 없습니다: {e}", port=ps.port, e=e))
            print(tr("  - Tera Term 등 다른 프로그램이 포트를 쓰고 있으면 먼저 닫아 주세요."))
            ports = ", ".join(d for d, _ in list_ports())
            print(tr("  - 사용 가능한 포트: {ports}", ports=ports or tr("(없음)")))
            port = ask_port()
            if port is None:
                return 1
            ps.port = port

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    events = EventLog(echo=True)
    recorder = Recorder()

    def on_row(t: datetime, values, iv):
        torque, rpm = ("--" if v is None else f"{v:.1f}" for v in values)
        period = tr("주기 {ms:4.0f} ms", ms=iv) if iv is not None else ""
        print(
            f"[{t.strftime('%H:%M:%S.%f')[:-3]}] #{recorder.count:<7} "
            f"Torque[{args.unit}]={torque:>9}  RPM={rpm:>9}   {period}"
        )

    rx = Receiver(recorder, events, on_row=on_row, show_raw=args.raw)
    print(tr("포트 : {desc}", desc=ps.describe()))
    print(tr("단위 : Torque = {unit} (장비 F-13 설정과 같아야 함), RPM", unit=args.unit))
    print(tr("저장 : {path}", path=outdir))
    path = unique_path(outdir, datetime.now(), args.suffix)
    recorder.start(path, value_columns(args.unit))
    print(tr("기록 : {path}", path=path))
    print(tr("종료 : Ctrl+C") + "\n")
    stop = threading.Event()
    rx.link_up()
    try:
        read_loop(ps.open, ser, rx, stop, events)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        s = recorder.stop()
        if s:
            print("\n" + tr("저장: {path}", path=s["path"]))
            for line in summary_lines(s):
                print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
