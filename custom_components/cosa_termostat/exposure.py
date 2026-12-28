"""Compare complete hours with similar indoor and outdoor conditions."""

from statistics import median, mean
from .outdoor import pick_source
from .thermal import valid

DAY = 86400


def observe_sky(hass, options, now):
    """Only already available HA states. Never query an external forecast."""
    wanted = options.get('outdoor_entity')
    wanted = wanted if wanted and wanted.startswith('weather.') else None
    state = pick_source(wanted, hass.states.get, [] if wanted else hass.states.async_all('weather'))
    sun = hass.states.get('sun.sun')
    if any(
        x is None or x.state in ('unknown', 'unavailable') or not 0 <= now - x.last_reported.timestamp() <= 10800
        for x in (state, sun)
    ):
        return None
    altitude = sun.attributes.get('elevation')
    clouds = state.attributes.get('cloud_coverage')
    if valid(altitude, 10, 90) and valid(clouds, 0, 100):
        return ('sun', clouds)
    return None


def compare_sun(rows):
    # Match disjoint bright/overcast pairs. A day cannot dominate the result.
    bright = [r for r in rows if r[1] == 'sun' and r[2] <= 25]
    overcast = [r for r in rows if r[1] == 'sun' and r[2] >= 75]
    used = set()
    differences = []
    for hour, _, _, gap, delta, target in bright:
        day = hour // DAY
        if day in used:
            continue
        matches = [
            r
            for r in overcast
            if r[0] // DAY not in used
            and r[0] // DAY != day
            and abs(hour % DAY - r[0] % DAY) <= 3600
            and abs(gap - r[3]) <= 2
            and abs(target - r[5]) <= 0.5
        ]
        if matches:
            pair = min(matches, key=lambda r: abs(gap - r[3]))
            differences.append(delta - pair[4])
            used.update((day, pair[0] // DAY))
    return {'pairs': len(differences), 'effect': median(differences) if len(differences) >= 3 else None}


def good(r, now):
    return (
        isinstance(r, list)
        and len(r) == 6
        and valid(r[0], now - 90 * DAY, now)
        and r[1] == 'sun'
        and valid(r[2], 0, 100)
        and valid(r[3], 3, 100)
        and valid(r[4], -10, 10)
        and valid(r[5], 5, 32)
    )


class Exposure:
    def __init__(self, rows, now):
        self.rows = [r for r in rows[-2160:] if good(r, now)] if isinstance(rows, list) else []
        self.last = None
        self.start = None
        self.values = []
        self.off_since = None

    def reset(self):
        self.start = self.off_since = self.last = None
        self.values = []

    def tick(self, now, sample, outdoor, thermal, sky):
        if (
            not sample
            or sample[5]
            or sample[3] not in ('manual', 'schedule')
            or thermal.paused
            or not valid(outdoor, -50, 45)
            or not valid(sample[0], -30, 60)
            or not valid(sample[1], 5, 32)
        ):
            self.reset()
            return False
        if self.last is not None and 0 <= now - self.last < 55 and not sample[2]:
            return False
        if self.last is not None and not 0 < now - self.last <= 90:
            self.reset()
        if sample[2]:
            self.reset()
            return False
        self.last = now
        if self.off_since is None:
            self.off_since = now
        if now - self.off_since < 3600:
            return False
        observation = sky()
        if observation is None:
            self.start = None
            return False
        kind, value = observation
        room, target = sample[:2]
        if self.start is None or self.kind != kind or self.target != target:
            if not thermal.fresh:
                self.start = None
                return False
            self.start, self.kind, self.initial, self.target = now, kind, room, target
            self.values = []
        self.values.append((value, room - outdoor))
        if now - self.start < 3600:
            return False
        at, self.start = self.start, None
        if not thermal.fresh:
            return False
        weather, gaps = zip(*self.values)
        row = [
            at,
            kind,
            round(mean(weather), 2),
            round(mean(gaps), 2),
            round((room - self.initial) * 3600 / (now - at), 3),
            target,
        ]
        if good(row, now):
            self.rows = [r for r in self.rows[-2159:] if r[0] >= now - 90 * DAY] + [row]
            return True
        return False
