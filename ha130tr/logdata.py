"""로거 CSV 읽기와 구간 분석 (화면과 무관한 순수 로직, 뷰어가 씀)."""

from __future__ import annotations

import csv
import math
from array import array
from pathlib import Path

import numpy as np

from .i18n import tr
from .recorder import GAP_MS


def series_label(col: str) -> str:
    """CSV 열 이름 → 그래프/표 표시 이름."""
    legacy = {"S1_Value": "Torque (S1)", "S2_Value": "RPM (S2)"}  # 초기 버전 로거 형식
    if col in legacy:
        return legacy[col]
    if col.startswith("Torque_"):
        return f"Torque [{col.split('_', 1)[1]}]"
    return col


class LogData:
    """로거 CSV 한 개. t = 시작부터 경과 초, series = {표시 이름: 값 배열}."""

    def __init__(self, path):
        self.path = Path(path)
        ts = []
        with open(self.path, newline="", encoding="utf-8-sig") as f:
            r = csv.reader(f)
            try:
                self.header = next(r)
            except StopIteration:
                raise ValueError(tr("빈 파일입니다.")) from None
            if "Timestamp" not in self.header:
                raise ValueError(tr("HA-130TR 로거 CSV 가 아닙니다 (Timestamp 열 없음)."))
            ti = self.header.index("Timestamp")
            ii = self.header.index("Interval_ms") if "Interval_ms" in self.header else None
            self.cols = [(i, h) for i, h in enumerate(self.header) if i not in (ti, ii) and not h.endswith("_Status")]
            vals = [array("d") for _ in self.cols]
            ivs = array("d")
            ncol = len(self.header)
            self.skipped = 0
            for row in r:
                if len(row) != ncol:  # 기록 중 잘린 마지막 줄 등
                    self.skipped += 1
                    continue
                try:
                    v = [float(row[i]) if row[i] else math.nan for i, _ in self.cols]
                    iv = float(row[ii]) if ii is not None and row[ii] else math.nan
                except ValueError:
                    self.skipped += 1
                    continue
                ts.append(row[ti])
                for k, x in enumerate(v):
                    vals[k].append(x)
                ivs.append(iv)

        if not ts:
            raise ValueError(tr("데이터 행이 없습니다."))
        try:
            self.t_abs = np.array(ts, dtype="datetime64[ms]")
        except ValueError:
            raise ValueError(tr("Timestamp 열을 읽을 수 없습니다.")) from None
        self.t = (self.t_abs - self.t_abs[0]).astype("int64") / 1000.0
        self.interval = np.frombuffer(ivs, dtype=float)
        self.series = {series_label(h): np.frombuffer(vals[k], dtype=float) for k, (_, h) in enumerate(self.cols)}
        self.sorted = bool(len(self.t) < 2 or np.all(np.diff(self.t) >= 0))

        # 그래프용: 끊김 위치에 NaN 을 넣어 선을 끊음
        dt = np.diff(self.t) * 1000
        gi = np.where(dt > GAP_MS)[0] + 1
        self.gap_count = len(gi)
        self.tp = np.insert(self.t, gi, self.t[gi - 1])
        self.yp = {k: np.insert(v, gi, np.nan) for k, v in self.series.items()}

    @property
    def n(self) -> int:
        return len(self.t)

    @property
    def duration(self) -> float:
        return float(self.t[-1]) if len(self.t) else 0.0

    def time_str(self, i: int) -> str:
        return np.datetime_as_string(self.t_abs[i], unit="ms").replace("T", " ")

    def index_range(self, x0: float, x1: float) -> tuple[int, int]:
        lo = int(np.searchsorted(self.t, x0, side="left"))
        hi = int(np.searchsorted(self.t, x1, side="right"))
        return lo, hi

    def nearest(self, x: float) -> int:
        i = int(np.searchsorted(self.t, x))
        if i <= 0:
            return 0
        if i >= len(self.t):
            return len(self.t) - 1
        return i if abs(self.t[i] - x) < abs(x - self.t[i - 1]) else i - 1

    def export(self, path, lo: int, hi: int) -> None:
        """원본 형식(헤더 그대로, Status 열 제외)으로 [lo, hi) 구간 저장."""
        ts = np.datetime_as_string(self.t_abs[lo:hi], unit="ms")
        names = list(self.series)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Timestamp", "Interval_ms"] + [h for _, h in self.cols])
            for k in range(hi - lo):
                iv = self.interval[lo + k]
                row = [ts[k].replace("T", " "), "" if math.isnan(iv) else f"{iv:.0f}"]
                for name in names:
                    v = self.series[name][lo + k]
                    row.append("" if math.isnan(v) else f"{v:.1f}")
                w.writerow(row)


def analyze(d: LogData, lo: int, hi: int):
    """[lo, hi) 구간 통계 → (일반 항목 [(이름, 값 글)], {시리즈: [(이름, 값)]}). 이름은 현재 언어로."""
    n = hi - lo
    t = d.t[lo:hi]
    dt = np.diff(t) * 1000
    normal = dt[dt <= GAP_MS]
    period = normal.mean() if normal.size else math.nan
    general = [
        (tr("시작 시각"), d.time_str(lo)),
        (tr("종료 시각"), d.time_str(hi - 1)),
        (tr("구간 길이"), f"{t[-1] - t[0]:,.3f} s"),
        (tr("구간 위치"), f"{t[0]:,.3f} ~ {t[-1]:,.3f} s"),
        (tr("샘플 수"), f"{n:,}"),
        (tr("평균 주기"), f"{period:.1f} ms" if normal.size else "-"),
        (tr("샘플링"), f"{1000 / period:.2f} Hz" if normal.size else "-"),
        (tr("수신 끊김"), tr("{n} 회", n=int((dt > GAP_MS).sum()))),
    ]
    stats = {}
    for name, y in d.series.items():
        ys = y[lo:hi]
        m = np.isfinite(ys)
        v, tv = ys[m], t[m]
        if not v.size:
            stats[name] = []
            continue
        i_min, i_max = int(np.argmin(v)), int(np.argmax(v))
        stats[name] = [
            (tr("평균"), float(v.mean())),
            (tr("표준편차"), float(v.std())),
            (tr("최소"), float(v[i_min])),
            (tr("최소 위치 [s]"), float(tv[i_min])),
            (tr("최대"), float(v[i_max])),
            (tr("최대 위치 [s]"), float(tv[i_max])),
            (tr("피크-피크"), float(v[i_max] - v[i_min])),
            ("RMS", float(np.sqrt(np.mean(v * v)))),
            (tr("시작값"), float(v[0])),
            (tr("끝값"), float(v[-1])),
            (tr("변화량 (끝-시작)"), float(v[-1] - v[0])),
            (tr("유효 샘플"), int(v.size)),
        ]
    return general, stats


def stat_keys(stats: dict) -> list[str]:
    return [k for k, _ in next((s for s in stats.values() if s), [])]


def fmt_num(v) -> str:
    if isinstance(v, (int, np.integer)):
        return f"{v:,}"
    if math.isnan(v):
        return "-"
    return f"{v:,.3f}"


def result_text(d: LogData, general, stats) -> str:
    """분석 결과를 탭으로 구분한 글로 (Excel 에 붙여넣기)."""
    lines = [f"{tr('파일')}\t{d.path.name}"]
    lines += [f"{k}\t{v}" for k, v in general]
    lines.append("")
    names = list(stats)
    lines.append("\t".join([tr("통계")] + names))
    for key in stat_keys(stats):
        row = [key]
        for name in names:
            v = dict(stats[name]).get(key, math.nan)
            row.append(str(v) if isinstance(v, (int, np.integer)) else ("" if math.isnan(v) else f"{v:.6g}"))
        lines.append("\t".join(row))
    return "\n".join(lines)
