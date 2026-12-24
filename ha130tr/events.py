"""이벤트 로그: 연결, 기록, 경고 같은 일을 시각과 함께 모아 둔다 (스레드 안전).

창은 seq 번호로 새 이벤트만 가져가 이벤트 로그 칸에 보여 주고,
콘솔 기록 모드는 echo=True 로 바로 출력한다. 모든 이벤트는 파이썬 logging 으로도 남긴다.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass

from .i18n import tr

log = logging.getLogger("ha130tr")


@dataclass(frozen=True)
class Event:
    seq: int
    wall_time: float
    level: str  # "INFO" | "WARN" | "ERROR"
    message: str


class EventLog:
    def __init__(self, maxlen: int = 5000, echo: bool = False):
        self._lock = threading.Lock()
        self._events: deque[Event] = deque(maxlen=maxlen)
        self._seq = 0
        self.echo = echo

    def add(self, level: str, message: str) -> None:
        with self._lock:
            self._seq += 1
            self._events.append(Event(self._seq, time.time(), level, message))
        pylevel = {"INFO": logging.INFO, "WARN": logging.WARNING, "ERROR": logging.ERROR}.get(level, logging.INFO)
        log.log(pylevel, message)
        if self.echo:
            prefix = {"WARN": tr("[경고] "), "ERROR": tr("[오류] ")}.get(level, "")
            print(f"{prefix}{message}", flush=True)

    def info(self, msg: str) -> None:
        self.add("INFO", msg)

    def warn(self, msg: str) -> None:
        self.add("WARN", msg)

    def error(self, msg: str) -> None:
        self.add("ERROR", msg)

    def since(self, seq: int) -> list[Event]:
        with self._lock:
            if not self._events or self._events[-1].seq <= seq:
                return []
            return [e for e in self._events if e.seq > seq]
