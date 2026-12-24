"""가상 HA-130TR (장비 없이 연습·시험·화면 캡처용).

serial.Serial 중 read_loop 가 쓰는 부분(read, in_waiting, reset_input_buffer, close)만 흉내 낸다.
실제 장비처럼 약 66 ms 마다 S1(토크), S2(회전수) 두 줄을 33 ms 간격으로 보낸다.
"""

from __future__ import annotations

import math
import random
import time

CYCLE_S = 0.066
LINE_GAP_S = 0.033


def sim_values(t: float) -> tuple[float, float]:
    """t 초의 (토크 kgf, 회전수 rpm): 천천히 오르내리는 회전수와 거기에 따라 변하는 토크."""
    rpm = 1500 + 1200 * math.sin(2 * math.pi * t / 40.0)
    torque = 2.0 + 0.004 * rpm + 1.5 * math.sin(2 * math.pi * t / 7.0)
    return torque + random.gauss(0, 0.08), rpm + random.gauss(0, 3.0)


class SimSerial:
    def __init__(self):
        self._t0 = time.perf_counter()
        self._next = 0  # 다음에 보낼 줄 번호 (짝수 = S1, 홀수 = S2)
        self._buf = b""
        self._open = True

    def _line_time(self, k: int) -> float:
        return self._t0 + (k // 2) * CYCLE_S + (k % 2) * LINE_GAP_S

    def _fill(self) -> None:
        now = time.perf_counter()
        while self._line_time(self._next) <= now:
            k = self._next
            torque, rpm = sim_values((k // 2) * CYCLE_S)
            if k % 2 == 0:
                self._buf += f"S1,NT,{torque:+08.1f}\r\n".encode("ascii")
            else:
                self._buf += f"S2,NT,{rpm:+08.1f}\r\n".encode("ascii")
            self._next += 1

    @property
    def in_waiting(self) -> int:
        self._fill()
        return len(self._buf)

    def read(self, size: int = 1) -> bytes:
        if not self._open:
            raise OSError("port closed")
        self._fill()
        if not self._buf:
            wait = min(0.1, max(0.0, self._line_time(self._next) - time.perf_counter()))
            time.sleep(wait)
            self._fill()
        out, self._buf = self._buf[:size], self._buf[size:]
        return out

    def reset_input_buffer(self) -> None:
        self._fill()
        self._buf = b""

    def close(self) -> None:
        self._open = False
