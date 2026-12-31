"""Small local event history. Only observed demand edges delimit a complete run."""

from dataclasses import dataclass, asdict, fields

MAX_GAP = 90  # s between two readings that follow each other
BRIDGED = 900  # s without readings that a run survives when it heats before and after, such as a restart
WARM = 0.2  # C below the target that counts as reached
TRIED = 3 * 3600  # s; a shorter run below the target ended because the target went down
REASONS = (None, 'start', 'gap', 'changed')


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
    readings: int = 0
    initial_age: float | None = None
    final_age: float | None = None
    seen: float | None = None  # last reading that still asked for heat
    reason: str | None = None  # why it is not clean; None in older records

    def spoil(self, reason):
        """The first reason counts."""
        if self.clean:
            self.clean, self.reason = False, reason

    def valid(self, now):
        return (
            valid(self.start, 0, now)
            and valid(self.initial, -30, 60)
            and valid(self.target, 5, 32)
            and type(self.clean) is bool
            and type(self.readings) is int
            and self.readings >= 0
            and self.reason in REASONS
            and (self.seen is None or valid(self.seen, self.start, now))
            and all(age is None or valid(age, 0, 21600) for age in (self.initial_age, self.final_age))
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
        self.last_report = None
        scores = data.get('scores')
        self.scores = (
            [
                r
                for r in scores[-100:]
                if isinstance(r, list)
                and len(r) == 3
                and valid(r[0], now - 90 * 86400, now)
                and valid(r[1], 0, 43200)
                and (valid(r[2], 60, 43200) or r[2] in ('timeout', 'interrupted'))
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

    def data(self):
        return {
            'scores': [list(r) for r in self.scores],
            'excluded': sorted(self.excluded),
            'runs': [asdict(r) for r in self.runs],
            'live': asdict(self.live) if self.live else None,
        }

    def prune(self, cutoff) -> bool:
        before = (len(self.scores), len(self.excluded), len(self.runs), self.live is not None)
        self.scores = [r for r in self.scores if r[0] >= cutoff]
        self.excluded = {h for h in self.excluded if h >= cutoff}
        self.runs = [r for r in self.runs if r.start >= cutoff]
        if self.live and self.live.start < cutoff:
            self.live = None
        return before != (len(self.scores), len(self.excluded), len(self.runs), self.live is not None)

    def finish(self, row, outcome):
        if 'estimate' in row:
            self.scores = [*self.scores[-99:], [row['start'], row['estimate'], outcome]]

    def accuracy(self, now):
        """Always of 90 days: a program with one rise a day gives at most seven predictions a week."""
        records = [r for r in self.scores if now - 90 * 86400 <= r[0] <= now]
        measured = [(estimate, actual) for _, estimate, actual in records if valid(actual, 60, 43200)]
        count = len(measured)
        return {
            'count': count,
            'timeouts': sum(r[2] == 'timeout' for r in records),
            'interrupted': sum(r[2] == 'interrupted' for r in records),
            'mae': sum(abs(e - a) for e, a in measured) / count if count else None,
            'fixed': sum(abs(3600 - a) for _, a in measured) / count if count else None,
            'late': sum(a - e > 600 for e, a in measured),
            'fixed_late': sum(a > 4200 for _, a in measured),
        }

    def outcomes(self, now, since) -> tuple[int, int]:
        """(reached the target, did not in three hours) of the runs that began after ``since``."""
        runs = [r for r in self.runs if since <= r.start and r.end <= now]
        reached = [r.final >= r.target - WARM for r in runs]
        missed = [not warm and r.end - r.start >= TRIED for r, warm in zip(runs, reached)]
        return sum(reached), sum(missed)

    def report(self, now, *, since=None):
        rows = [r for r in reversed(self.runs) if r.end <= now and (since is None or r.start >= since)]
        durations = [r.end - r.start for r in rows if r.clean]
        return {
            'runs': [asdict(r) for r in rows],
            'paused': self.paused,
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

    def observe(self, now, sample, age=0):
        if not sample or self.last is None or not 0 < now - self.last <= MAX_GAP:
            self.previous = None
        self.last = now
        if not sample:
            return
        if self.paused:
            hour = int(now // 3600) * 3600
            if hour not in self.excluded:
                self.excluded = {h for h in self.excluded if h >= hour - 91 * 86400}
                self.excluded.add(hour)
        room, target, heat, mode, _, window = sample
        normal = not window and mode in ('manual', 'schedule')
        age = age if valid(age, 0, 21600) else None
        stamp = now - age if age is not None else None
        if heat and self.live is None:
            self.live = Run(now, room, target, initial_age=age, seen=now)
            if self.previous is not False:
                self.live.spoil('start')
            self.last_report = None
        if self.live:
            unseen = None if self.live.seen is None else now - self.live.seen
            lost = unseen is None or not 0 <= unseen <= (BRIDGED if heat else MAX_GAP)
            if lost:
                self.live.spoil('gap')
            if not normal or self.live.target != target:
                self.live.spoil('changed')
            if (
                stamp is not None
                and stamp >= self.live.start - 0.5
                and (self.last_report is None or stamp > self.last_report + 0.5)
            ):
                self.live.readings += 1
                self.last_report = stamp
            if heat:
                self.live.seen = now
            else:
                run, self.live = self.live, None
                # It ended somewhere in the gap: only the part that was seen is sure.
                end = min(now, run.seen) if lost and run.seen is not None else now
                if end > run.start:
                    run.end, run.final, run.final_age = end, room, None if lost else age
                    self.runs = (self.runs + [run])[-50:]
        self.previous = heat
