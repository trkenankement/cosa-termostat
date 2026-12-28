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
    speed = wind_speed(state.attributes)
    if valid(altitude, -90, -6) and speed is not None:
        return ('wind', speed)
    return None


def wind_speed(attrs):
    factor = {'km/h': 1, 'm/s': 3.6, 'mph': 1.609344, 'kn': 1.852, 'kt': 1.852, 'miph': 1.609344}.get(
        attrs.get('wind_speed_unit')
    )
    raw = attrs.get('wind_speed')
    return raw * factor if factor and valid(raw, 0, 250 / factor) else None


def compare_wind(rows):
    # One estimate per night limits the weight of a single storm.
    grouped = {}
    for at, kind, wind, gap, duty, _ in rows:
        if kind == 'wind':
            grouped.setdefault((at + 12 * 3600) // DAY, []).append((wind, duty / gap))
    nights = [(median(a), median(b)) for observations in grouped.values() for a, b in [tuple(zip(*observations))]]
    result = {'nights': len(nights), 'effect': None}
    if len(nights) < 6:
        return result
    nights.sort()
    n = len(nights) // 3
    if median(v for v, _ in nights[-n:]) - median(v for v, _ in nights[:n]) < 15:
        return result
    slopes = [(y2 - y) / (x2 - x) for i, (x, y) in enumerate(nights) for x2, y2 in nights[i + 1 :] if x2 - x >= 5]
    slope = median(slopes)
    intercept = median(y - x * slope for x, y in nights)
    if intercept > 0:
        result['effect'] = round(1000 * slope / intercept, 1)
    return result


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
        and ((r[1] == 'sun' and valid(r[2], 0, 100)) or (r[1] == 'wind' and valid(r[2], 0, 250) and valid(r[4], 0, 1)))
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
        room, target, heat = sample[:3]
        if self.start is not None and target != self.target:
            self.start = None
        if heat:
            self.off_since = None
            if self.start is not None and self.kind == 'sun':
                self.start = None
        elif self.off_since is None:
            self.off_since = now
        if self.start is not None and self.kind == 'wind' and abs(room - target) > 0.5:
            self.start = None
        if self.last is not None and 0 <= now - self.last < 55 and self.was_heating == heat:
            return False
        if self.last is not None and not 0 < now - self.last <= 90:
            self.reset()
            if not heat:
                self.off_since = now
        if self.start is not None and self.was_heating:
            self.seconds += now - self.last
        self.last, self.was_heating = now, heat
        observation = sky()
        if observation is None:
            self.start = None
            return False
        kind, value = observation
        if (kind == 'sun' and (self.off_since is None or now - self.off_since < 3600)) or (
            kind == 'wind' and abs(room - target) > 0.5
        ):
            self.start = None
            return False
        if self.start is None or self.kind != kind or self.target != target:
            if not thermal.fresh:
                self.start = None
                return False
            self.seconds = 0
            self.start, self.kind, self.initial, self.target = now, kind, room, target
            self.values = []
        self.values.append((value, room - outdoor))
        if now - self.start < 3600:
            return False
        at, self.start = self.start, None
        if not thermal.fresh:
            return False
        if kind == 'wind' and (abs(room - self.initial) > 0.3 or not 0 < self.seconds < now - at):
            return False
        weather, gaps = zip(*self.values)
        row = [
            at,
            kind,
            round(mean(weather), 2),
            round(mean(gaps), 2),
            round(self.seconds / (now - at), 4)
            if kind == 'wind'
            else round((room - self.initial) * 3600 / (now - at), 3),
            target,
        ]
        if good(row, now):
            self.rows = [r for r in self.rows[-2159:] if r[0] >= now - 90 * DAY] + [row]
            return True
        return False
