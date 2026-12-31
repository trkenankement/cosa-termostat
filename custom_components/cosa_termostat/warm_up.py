"""How long the home takes to warm up, from the timed warm-ups. Pure arithmetic: docs/isi-karnesi.md"""

from __future__ import annotations

from statistics import median

RECENT = 90 * 86400  # s; a home changes: new windows, another radiator
WARMUPS_NEEDED = 3


def pace_of(warmups) -> tuple[float, float, float]:
    """Hours for 1 C as ``base + slope * (outdoor - mean)``: (base, slope, mean outdoor).

    Without enough different weather the slope is 0 and the middle one counts.
    """
    paces = [(row[5], row[1] / 3600 / (row[3] - row[2])) for row in warmups]
    middle = median(pace for _out, pace in paces)
    known = [(out, pace) for out, pace in paces if out is not None]
    if not known:
        return middle, 0.0, 0.0
    mean = sum(out for out, _pace in known) / len(known)
    spread = sum((out - mean) ** 2 for out, _pace in known)
    if len(known) < 8 or spread < 4.0 * len(known):
        return middle, 0.0, mean
    level = sum(pace for _out, pace in known) / len(known)
    slope = sum((out - mean) * (pace - level) for out, pace in known) / spread
    # Warmer weather cannot slow a warm-up; such a slope is noise.
    return (level, slope, mean) if slope < 0 else (middle, 0.0, mean)


def warm_up_seconds(warmups, now: float, rise: float, outdoor: float | None) -> float | None:
    """Expected time for ``rise`` C more at this outdoor temperature."""
    rows = [row for row in warmups if now - RECENT <= row[0] <= now]
    if len(rows) < WARMUPS_NEEDED or rise <= 0:
        return None
    base, slope, mean = pace_of(rows)
    pace = base if outdoor is None else base + slope * (outdoor - mean)
    return max(pace, base / 3) * rise * 3600
