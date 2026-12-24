r"""HA-130TR 시리얼 수신: 포트 설정, 줄 파싱, 사이클 조립, 끊김 시 재연결.

수신 형식 (매뉴얼 10장 RS232C Stream mode, 16 bytes/줄):
    S1,NT,-00001.4<CR><LF>     S1 = CH1 = TORQUE
    S2,NT,+00000.0<CR><LF>     S2 = CH2 = RPM
    (",NT," 는 고정문자)

수신과 그래프 버퍼는 기록 여부와 관계없이 항상 동작하고, 기록 중일 때만 Recorder 가 CSV 에 쓴다.
"""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime

import serial
import serial.tools.list_ports

from .events import EventLog
from .i18n import tr
from .recorder import GAP_MS, Recorder

LINE_RE = re.compile(r"^\s*S(\d)\s*,\s*NT\s*,\s*([+-]?\s*\d+(?:\.\d+)?)\s*$", re.IGNORECASE)
CHANNELS = ("1", "2")  # S1 = Torque, S2 = RPM. 순서 = CSV 값 열 순서
LAST_CH = "2"
BAUDS = (2400, 4800, 9600)  # 장비 F-10
PARITY = {"N": serial.PARITY_NONE, "E": serial.PARITY_EVEN, "O": serial.PARITY_ODD}
STOPBITS = {1: serial.STOPBITS_ONE, 2: serial.STOPBITS_TWO}
# 장비 F-13 Force unit 설정값과 같게 고른다 (장비는 단위를 보내지 않음). CSV 열 이름(Torque_<단위>)과 그래프 축에 쓰임
UNITS = ("N.m", "kgf", "N", "lb", "kgcm2", "bar", "MPa")
DEFAULT_UNIT = "N.m"

NO_DATA_SEC = 2.0  # 이 시간 동안 수신이 없으면 경고 (정상 주기 ~66 ms)
RECONNECT_SEC = 1.0  # 통신 끊김 시 다시 연결을 시도하는 간격
PLOT_BUFFER = 600 * 20  # 그래프 최대 표시 구간(600 s)을 채울 만큼 (15 Hz 기준 여유)
BAD_LINE_REPORT = 10  # 형식이 맞지 않는 줄은 처음 N개 + 이후 100개마다 알림
SIM_PORT = "SIM"  # 가상 장비 (장비 없이 연습·시험용, --sim 으로 목록에 나옴)


def list_ports() -> list[tuple[str, str]]:
    """[(장치 이름, 설명)] — COM 번호 순."""

    def key(p):
        d = p.device
        num = "".join(ch for ch in d if ch.isdigit())
        return (d.rstrip("0123456789"), int(num) if num else 0)

    return [(p.device, p.description or "") for p in sorted(serial.tools.list_ports.comports(), key=key)]


@dataclass
class PortSettings:
    port: str
    baud: int = 9600
    parity: str = "N"
    databits: int = 8
    stopbits: int = 1

    def describe(self) -> str:
        return f"{self.port} ({self.baud}, {self.databits}{self.parity}{self.stopbits})"

    def open(self):
        if self.port.upper() == SIM_PORT:
            from .sim import SimSerial

            return SimSerial()
        s = serial.Serial(
            self.port,
            self.baud,
            bytesize=self.databits,
            parity=PARITY[self.parity],
            stopbits=STOPBITS[self.stopbits],
            timeout=0.1,
        )
        s.reset_input_buffer()
        return s


class Receiver:
    """줄 파싱 → 사이클(S1+S2) 조립 → recorder.write → 그래프 버퍼.

    on_row(t, values, interval_ms): 기록한 행마다 호출 (콘솔 기록 모드의 화면 출력용).
    """

    def __init__(self, recorder: Recorder, events: EventLog, on_row=None, show_raw: bool = False):
        self.recorder = recorder
        self.events = events
        self.on_row = on_row
        self.show_raw = show_raw
        self.record: dict[str, float] = {}  # ch → 값 (진행 중인 사이클)
        self.rec_time: datetime | None = None  # 사이클 첫 줄 수신 시각
        self.rec_perf = 0.0
        self.last_time: datetime | None = None  # 직전 사이클 시작 시각 (수신 주기용)
        self.synced = False  # 사이클 시작(S1)을 받았는지
        self.cycles = 0  # 받은 사이클 수 (기록 여부와 무관)
        self.bad_lines = 0
        self.recent: deque[float] = deque(maxlen=50)  # 최근 수신 주기 (ms)
        self.latest: dict[str, float | None] = {ch: None for ch in CHANNELS}

        # 연결/수신 상태 (화면에서 읽음)
        self.last_rx = time.perf_counter()  # 마지막 유효 줄 수신 (perf_counter)
        self.port_open = False
        self.cycles_at_connect = 0

        # 그래프 시간축: 연결해 있는 동안만 흐르는 시계 (연결 전이나 끊은 뒤에는 멈춰서 그래프가 흘러가지 않음)
        self._clock_acc = 0.0  # 지난 연결들 동안 흐른 시간 (s)
        self._clock_start: float | None = None  # 지금 연결을 시작한 때 (perf_counter), 연결 안 됨이면 None

        # 그래프용 데이터 (수신 스레드가 쓰고 화면이 읽음)
        self.lock = threading.Lock()
        self.plot_t: deque[float] = deque(maxlen=PLOT_BUFFER)
        self.plot_v = {ch: deque(maxlen=PLOT_BUFFER) for ch in CHANNELS}

    # ------------------------------------------------------------ 상태
    def start_clock(self) -> None:
        """연결: 그래프 시계를 다시 흐르게 한다. 지난 데이터가 있으면 선을 끊어 둔다 (연결하지 않은 동안은 이어 그리지 않음)."""
        with self.lock:
            if self._clock_start is not None:
                return
            if self.plot_t:
                self.plot_t.append(self._clock_acc)
                for d in self.plot_v.values():
                    d.append(float("nan"))
            self._clock_start = time.perf_counter()

    def stop_clock(self) -> None:
        """연결 해제: 그래프 시계를 멈춘다."""
        with self.lock:
            if self._clock_start is not None:
                self._clock_acc += time.perf_counter() - self._clock_start
                self._clock_start = None

    def _clock_at(self, perf: float) -> float:
        if self._clock_start is None:
            return self._clock_acc
        return self._clock_acc + max(0.0, perf - self._clock_start)

    def elapsed(self) -> float:
        """그래프 시간축의 현재 시각 (s): 연결해 있던 시간의 합."""
        with self.lock:  # 연결 해제 중에 반쯤 바뀐 값을 읽지 않도록
            return self._clock_at(time.perf_counter())

    def link_up(self) -> None:
        """포트를 (다시) 열었음: 받다 만 사이클은 버리고 다음 S1 부터 다시 시작."""
        self.record = {}
        self.synced = False
        self.port_open = True
        self.last_rx = time.perf_counter()
        self.cycles_at_connect = self.cycles

    def period_ms(self) -> float | None:
        """최근 수신 주기 평균 (ms). USB 변환기 때문에 한 번씩은 64/80 ms 로 흔들리므로 평균을 보여 준다."""
        if not self.recent:
            return None
        return sum(self.recent) / len(self.recent)

    def silent_s(self) -> float:
        return time.perf_counter() - self.last_rx

    # ------------------------------------------------------------ 파싱
    def process_line(self, line: str) -> None:
        line = line.strip()
        if not line:
            return
        if self.show_raw:
            print(f"  RAW: {line}")
        m = LINE_RE.match(line)
        if not m or m.group(1) not in CHANNELS:
            self.bad_lines += 1
            if self.bad_lines <= BAD_LINE_REPORT or self.bad_lines % 100 == 0:
                self.events.warn(tr("형식이 맞지 않는 줄 무시 #{n}: {line}", n=self.bad_lines, line=repr(line)))
            return
        self.last_rx = time.perf_counter()
        ch = m.group(1)
        value = float(m.group(2).replace(" ", ""))

        # 사이클 중간(S2)부터 받으면 첫 S1 이 올 때까지 기다림
        if not self.synced:
            if ch != "1":
                return
            self.synced = True
        # 같은 채널이 다시 오면(데이터 누락 등) 이전 사이클을 먼저 처리
        if ch in self.record:
            self.flush_record()
        if not self.record:
            self.rec_time = datetime.now()
            self.rec_perf = time.perf_counter()
        self.record[ch] = value
        if ch == LAST_CH:
            self.flush_record()

    def flush_record(self) -> None:
        if not self.record:
            return
        t = self.rec_time
        iv = None
        if self.last_time is not None:
            iv = (t - self.last_time).total_seconds() * 1000
            if iv <= GAP_MS:
                self.recent.append(iv)
        self.last_time = t
        values = [self.record.get(ch) for ch in CHANNELS]
        written = self.recorder.write(t, values)
        with self.lock:
            self.cycles += 1
            self.plot_t.append(self._clock_at(self.rec_perf))
            for ch, v in zip(CHANNELS, values):
                self.plot_v[ch].append(float("nan") if v is None else v)
                if v is not None:
                    self.latest[ch] = v
        if written and self.on_row is not None:
            self.on_row(t, values, iv)
        self.record = {}
        self.rec_time = None

    # ------------------------------------------------------------ 그래프
    def arrays(self):
        """그래프용 복사본 (t, {ch: 값}) — numpy 배열."""
        import numpy as np

        with self.lock:
            t = np.fromiter(self.plot_t, float, len(self.plot_t))
            v = {ch: np.fromiter(d, float, len(d)) for ch, d in self.plot_v.items()}
        return t, v

    def clear_plot(self) -> None:
        with self.lock:
            self.plot_t.clear()
            for d in self.plot_v.values():
                d.clear()


def read_loop(open_port, ser, rx: Receiver, stop: threading.Event, events: EventLog) -> None:
    """시리얼 수신 → 줄 분리 → Receiver. 끊기면 RECONNECT_SEC 마다 다시 연결. stop 이 설정되면 끝낸다."""
    warned_no_data = False
    try:
        while not stop.is_set():
            # ---- (다시) 연결 ----
            if ser is None:
                try:
                    ser = open_port()
                except (serial.SerialException, OSError, ValueError):
                    stop.wait(RECONNECT_SEC)
                    continue
                rx.link_up()
                msg = tr("시리얼 포트 다시 연결됨")
                if rx.recorder.active:
                    msg += tr(" - 같은 파일에 이어서 기록합니다.")
                events.info(msg)

            buf = b""
            first_line = True  # (다시) 연결 직후 중간부터 받은 첫 조각은 버림
            announced = False
            try:
                while not stop.is_set():
                    chunk = ser.read(ser.in_waiting or 1)
                    if chunk:
                        buf += chunk
                        # CR, LF, CRLF 모두 줄 구분자로 처리
                        parts = re.split(rb"\r\n|\r|\n", buf)
                        buf = parts.pop()
                        if parts and first_line:
                            parts.pop(0)
                            first_line = False
                        for p in parts:
                            rx.process_line(p.decode("ascii", errors="replace"))
                        if len(buf) > 1024:  # 줄 구분자가 없는 비정상 데이터 보호
                            buf = b""
                    if not announced and rx.cycles > rx.cycles_at_connect:
                        announced = True
                        events.info(tr("데이터 수신 시작"))

                    # 수신 없음 감시
                    silent = rx.silent_s()
                    if silent > NO_DATA_SEC and not warned_no_data:
                        warned_no_data = True
                        events.warn(
                            tr(
                                "{sec:.0f}초 이상 데이터 수신 없음 (장비 전원 / 케이블 / 통신 속도 / F-09 ID=00 확인)",
                                sec=NO_DATA_SEC,
                            )
                        )
                    elif silent <= NO_DATA_SEC and warned_no_data:
                        warned_no_data = False
                        events.info(tr("데이터 수신 재개"))
            except (serial.SerialException, OSError) as e:
                rx.port_open = False
                events.error(
                    tr("시리얼 통신 끊김: {e} — {sec:.0f}초마다 다시 연결을 시도합니다.", e=e, sec=RECONNECT_SEC)
                )
                try:
                    ser.close()
                except Exception:
                    pass
                ser = None
    finally:
        rx.port_open = False
        if ser is not None:
            try:
                ser.close()
            except Exception:
                pass
        stop.set()  # 예상하지 못한 예외로 끝나도 연결이 끝났음을 알 수 있게
