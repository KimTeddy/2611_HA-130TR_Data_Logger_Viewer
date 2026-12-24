"""CSV 기록: 파일 이름 규칙과 기록 시작/종료 (프로그램을 끄지 않고 여러 번 기록 가능).

파일 이름: HA130TR_<기록 시작 시각>[_접미사].csv  (같은 이름이 있으면 ' (2)', ' (3)' … 을 붙임)
CSV 열  : Timestamp, Interval_ms, Torque_<단위>, RPM  (UTF-8 BOM, 한 사이클(S1~S2)당 한 행)
"""

from __future__ import annotations

import csv
import math
import re
import threading
import time
from datetime import datetime
from pathlib import Path

from .i18n import tr

FILE_PREFIX = "HA130TR"
INVALID_FN = re.compile(r'[\\/:*?"<>|\x00-\x1f]')  # Windows 파일 이름 금지 문자
GAP_MS = 2000  # 이 간격보다 크면 수신 끊김 구간 (통계에서 빼고, 뷰어는 선을 끊음)


def clean_suffix(text: str | None) -> str:
    """접미사 입력값 → 파일 이름에 쓸 수 있는 문자열 (금지 문자는 '_', 앞뒤 공백/마침표 제거, 최대 80자)."""
    s = INVALID_FN.sub("_", (text or "").strip()).strip(" .")
    return s[:80]


def csv_name(start: datetime, suffix: str | None) -> str:
    """HA130TR_YYYYMMDD_HHMMSS[_접미사].csv"""
    s = clean_suffix(suffix)
    return f"{FILE_PREFIX}_{start:%Y%m%d_%H%M%S}" + (f"_{s}" if s else "") + ".csv"


def name_preview(suffix: str | None) -> str:
    """기록 전 미리보기용 이름 (시각 자리는 <시작시각>)."""
    return csv_name(datetime(2000, 1, 1), suffix).replace("20000101_000000", tr("<시작시각>"))


def unique_path(outdir, start: datetime, suffix: str | None) -> Path:
    """같은 이름이 있으면 (2), (3)... 을 붙여 덮어쓰기 방지."""
    base = csv_name(start, suffix)[: -len(".csv")]
    p = Path(outdir) / f"{base}.csv"
    k = 2
    while p.exists():
        p = Path(outdir) / f"{base} ({k}).csv"
        k += 1
    return p


def value_columns(unit: str) -> list[str]:
    """CSV 값 열 이름 (채널 순서)."""
    return [f"Torque_{unit}", "RPM"]


class Recorder:
    """기록 중일 때만 CSV 에 쓴다. 수신 스레드(write)와 화면 스레드(start/stop)가 함께 쓰므로 lock 사용."""

    def __init__(self):
        self.lock = threading.Lock()
        self.f = None
        self.path: Path | None = None
        self.count = 0
        self.started: datetime | None = None
        self._t_start = 0.0

    @property
    def active(self) -> bool:
        return self.f is not None

    @property
    def elapsed_s(self) -> float:
        return time.perf_counter() - self._t_start if self.f is not None else 0.0

    def start(self, path, columns: list[str]) -> None:
        with self.lock:
            if self.f is not None:
                raise RuntimeError("already recording")
            f = open(path, "x", newline="", encoding="utf-8-sig")  # x: 기존 파일 덮어쓰기 금지
            self.w = csv.writer(f)
            self.w.writerow(["Timestamp", "Interval_ms"] + list(columns))
            f.flush()
            self.f, self.path = f, Path(path)
            self.started = datetime.now()
            self._t_start = time.perf_counter()
            self.count = 0
            self.first_time = self.last_time = None
            self.iv_n, self.iv_sum, self.iv_min, self.iv_max = 0, 0.0, math.inf, 0.0
            self.gaps = 0

    def write(self, t: datetime, values) -> bool:
        """한 사이클 기록. 기록 중이 아니거나 기록 시작 전에 시작된 사이클이면 False."""
        with self.lock:
            if self.f is None or t < self.started:
                return False
            interval = ""
            if self.last_time is not None:
                iv = (t - self.last_time).total_seconds() * 1000
                interval = f"{iv:.0f}"  # CSV 에는 끊김 공백도 그대로 남김
                if iv <= GAP_MS:  # 통계는 장비 주기만 (끊김 공백 제외)
                    self.iv_n += 1
                    self.iv_sum += iv
                    self.iv_min = min(self.iv_min, iv)
                    self.iv_max = max(self.iv_max, iv)
                else:
                    self.gaps += 1
            else:
                self.first_time = t
            self.last_time = t
            self.w.writerow(
                [t.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3], interval]
                + ["" if v is None else f"{v:.1f}" for v in values]
            )
            self.f.flush()  # 비정상 종료돼도 여기까지는 남음
            self.count += 1
            return True

    def stop(self) -> dict | None:
        """기록 종료 → 요약 dict (기록 중이 아니면 None)."""
        with self.lock:
            if self.f is None:
                return None
            self.f.close()
            self.f = None
            dur = (self.last_time - self.first_time).total_seconds() if self.first_time and self.last_time else 0.0
            return dict(
                path=self.path,
                rows=self.count,
                duration=dur,
                gaps=self.gaps,
                iv_mean=self.iv_sum / self.iv_n if self.iv_n else None,
                iv_min=self.iv_min if self.iv_n else None,
                iv_max=self.iv_max if self.iv_n else None,
            )


def summary_lines(s: dict) -> list[str]:
    """기록 요약 (경로 제외): 행 수·길이, 주기, 끊김."""
    lines = [tr("{rows:,} 행, 길이 {dur:,.1f} s", rows=s["rows"], dur=s["duration"])]
    if s["iv_mean"] is not None:
        lines.append(
            tr(
                "주기: 평균 {mean:.1f} ms, 최소 {lo:.0f} ms, 최대 {hi:.0f} ms",
                mean=s["iv_mean"],
                lo=s["iv_min"],
                hi=s["iv_max"],
            )
        )
    if s["gaps"]:
        lines.append(tr("수신 끊김 구간: {n}회 (CSV 의 Interval_ms > {ms} 인 행)", n=s["gaps"], ms=GAP_MS))
    return lines
