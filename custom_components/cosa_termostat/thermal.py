"""Small local event history. Only observed demand edges delimit a complete run."""

from statistics import median
from dataclasses import dataclass, asdict, fields


def valid(x, lo, hi):
    return type(x) in (int, float) and lo <= x <= hi


@dataclass
class Run:
    start: float
    initial: float
    target: float
    end: float | None = None
    final: float | None = None
    clean: bool = True
    peak: float | None = None
    delay: float | None = None
    band: float | None = None

    def valid(self, now):
        return (
            valid(self.start, 0, now)
            and valid(self.initial, -30, 60)
            and valid(self.target, 5, 32)
            and type(self.clean) is bool
            and (self.band is None or valid(self.band, 0, 5))
            and (
                (self.peak is None and self.delay is None)
                or (valid(self.final, -30, 60) and valid(self.peak, self.final, 60) and valid(self.delay, 0, 2700))
            )
            and (
                (self.end is None and self.final is None)
                or (valid(self.end, self.start, now) and valid(self.final, -30, 60))
            )
        )


def restore(data, now):
    if not isinstance(data, dict):
        return None
    try:
        row = Run(**{k.name: data[k.name] for k in fields(Run) if k.name in data})
        return row if row.valid(now) else None
    except TypeError:
        return None


class Thermal:
    def __init__(self, data, now):
        data = data if isinstance(data, dict) else {}
        rows = data.get('runs')
        self.runs = (
            [r for d in rows[-50:] if (r := restore(d, now)) and r.end is not None] if isinstance(rows, list) else []
        )
        self.live = restore(data.get('live'), now)
        if self.live and self.live.end is not None:
            self.live = None
        self.after = None
        self.reading = None
        self.fresh = False
        self.upper = None
        self.eligible = False
        scores = data.get('scores')
        self.scores = (
            [
                r
                for r in scores[-100:]
                if isinstance(r, list)
                and len(r) == 3
                and valid(r[0], now - 90 * 86400, now)
                and valid(r[1], 0, 43200)
                and valid(r[2], 60, 43200)
            ]
            if isinstance(scores, list)
            else []
        )
        self.paused = False
        paused = data.get('excluded')
        self.excluded = {h for h in paused if valid(h, now - 91 * 86400, now)} if isinstance(paused, list) else set()
        self.last = None
        self.previous = None

    def pause(self, value):
        self.paused = value
        if value:
            self.after = None
            self.eligible = False

    def data(self):
        return {
            'scores': [list(r) for r in self.scores],
            'excluded': sorted(self.excluded),
            'runs': [asdict(r) for r in self.runs],
            'live': asdict(self.live) if self.live else None,
        }

    def prune(self, cutoff):
        self.scores = [r for r in self.scores if r[0] >= cutoff]
        self.excluded = {h for h in self.excluded if h >= cutoff}
        self.runs = [r for r in self.runs if r.start >= cutoff]
        if self.live and self.live.start < cutoff:
            self.live = None

    def accuracy(self, now):
        scores = [r for r in self.scores if now - 90 * 86400 <= r[0] <= now]
        if not scores:
            return None
        errors = [abs(expected - actual) for _, expected, actual in scores]
        return {
            'count': len(errors),
            'mae': sum(errors) / len(errors),
            'within': sum(e <= 600 for e in errors) / len(errors),
            'fixed': sum(abs(actual - 3600) for _, _, actual in scores) / len(errors),
        }

    def report(self, now):
        rows = [r for r in reversed(self.runs) if r.end <= now]
        peaks = [r for r in rows if r.clean and r.peak is not None]
        excess = [max(0, r.peak - r.target) for r in peaks]
        bands = [max(0, r.peak - r.target - r.band) for r in peaks if r.band is not None]
        durations = [r.end - r.start for r in rows if r.clean]
        return {
            'runs': [asdict(r) for r in rows],
            'accuracy': self.accuracy(now),
            'paused': self.paused,
            'afterheat': {
                'count': len(peaks),
                'rise': median(r.peak - r.final for r in peaks),
                'delay': median(r.delay for r in peaks),
            }
            if len(peaks) >= 3
            else None,
            'overshoot': {
                'mean': sum(excess) / len(excess),
                'max': max(excess),
                'count': len(excess),
                'above': sum(d > 1e-6 for d in bands),
                'known': len(bands),
            }
            if len(excess) >= 3
            else None,
            'short': sum(x < 300 for x in durations),
            'complete': len(durations),
            'frequent': any(
                a.clean
                and b.clean
                and c.clean
                and a.end - a.start < 300
                and b.end - b.start < 300
                and c.end - c.start < 300
                and 0 < c.start < b.start < a.start
                and a.end - c.start <= 3600
                for a, b, c in zip(rows, rows[1:], rows[2:])
            ),
        }

    def _track(self, now, room, target, heat):
        run = self.after
        if run is None:
            return
        elapsed = now - run.end
        if target != run.target or self.paused or elapsed <= 0:
            self.after = None
            return
        if not heat and elapsed <= 2700 and self.reading is not None and self.reading != self.seen:
            self.seen = self.reading
            self.count += 1
            self.latest = elapsed
            if room > self.high:
                self.high, self.delay = room, elapsed
        if heat or elapsed >= 2700:
            if self.count >= 2 and self.latest >= 600:
                run.peak, run.delay = self.high, self.delay
            self.after = None

    def observe(self, now, sample):
        continuous = self.last is not None and 0 < now - self.last <= 90
        if not continuous or not sample:
            self.after = None
            self.previous = None
            if self.live:
                self.live.clean = False
        self.last = now
        if not sample:
            return
        if self.paused:
            hour = int(now // 3600) * 3600
            if hour not in self.excluded:
                self.excluded = {h for h in self.excluded if h >= hour - 91 * 86400}
                self.excluded.add(hour)
        room, target, heat, mode, _, window = sample
        clean = not window and mode in ('manual', 'schedule')
        if not clean:
            self.after = None
        self._track(now, room, target, heat)
        if heat and self.previous is False:
            self.eligible = not self.paused
            self.live = Run(now, room, target, clean=clean)
        if self.live:
            self.eligible &= not self.paused
            self.live.clean &= clean and self.live.target == target
            if not heat:
                run, self.live = self.live, None
                if now > run.start:
                    run.end, run.final = now, room
                    self.runs = (self.runs + [run])[-50:]
                    if run.clean and self.eligible and self.fresh:
                        run.band = self.upper
                        self.after, self.high, self.seen = run, room, self.reading
                        self.count = self.delay = self.latest = 0
        self.previous = heat
