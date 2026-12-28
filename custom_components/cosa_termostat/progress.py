"""Local evidence of heating progress. Absence of readings is never a fault diagnosis."""


class Progress:
    def __init__(self):
        self.reset()

    def reset(self):
        self.slow = None
        self.watch = None
        self.last = None

    def observe(self, now, sample, thermal, pace):
        if not sample or thermal.paused or sample[5] or sample[3] not in ('manual', 'schedule'):
            self.reset()
            return
        if self.last is not None and not 0 < now - self.last <= 90:
            self.reset()
        self.last = now
        room, target, heat = sample[:3]
        self.slow = False if thermal.fresh else None
        if not heat or target - room < 1:
            self.watch = None
            return
        if self.watch and (self.watch[1] != target or room - self.watch[2] >= 0.2 - 1e-6):
            self.watch = None
        if not thermal.fresh:
            return
        if not self.watch:
            predicted = pace()
            # Allow extra time for a home that is normally slow to heat.
            limit = max(7200, 0.5 * predicted) if predicted else 7200
            self.watch = (now, target, room, thermal.reading, limit)
        start, _, _, first, limit = self.watch
        self.slow = now - start >= limit and thermal.reading != first
