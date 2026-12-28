"""Small local event history. Only observed demand edges delimit a complete run."""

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

    def valid(self, now):
        return (
            valid(self.start, 0, now)
            and valid(self.initial, -30, 60)
            and valid(self.target, 5, 32)
            and type(self.clean) is bool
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
        self.last = None
        self.previous = None

    def data(self):
        return {'runs': [asdict(r) for r in self.runs], 'live': asdict(self.live) if self.live else None}

    def prune(self, cutoff):
        self.runs = [r for r in self.runs if r.start >= cutoff]
        if self.live and self.live.start < cutoff:
            self.live = None

    def report(self, now):
        rows = [r for r in reversed(self.runs) if r.end <= now]
        durations = [r.end - r.start for r in rows if r.clean]
        return {
            'runs': [asdict(r) for r in rows],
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

    def observe(self, now, sample):
        continuous = self.last is not None and 0 < now - self.last <= 90
        if not continuous or not sample:
            self.previous = None
            if self.live:
                self.live.clean = False
        self.last = now
        if not sample:
            return
        room, target, heat, mode, _, window = sample
        clean = not window and mode in ('manual', 'schedule')
        if heat and self.previous is False:
            self.live = Run(now, room, target, clean=clean)
        if self.live:
            self.live.clean &= clean and self.live.target == target
            if not heat:
                run, self.live = self.live, None
                if now > run.start:
                    run.end, run.final = now, room
                    self.runs = (self.runs + [run])[-50:]
        self.previous = heat
