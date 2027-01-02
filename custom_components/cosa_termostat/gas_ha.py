"""The gas source: read from Home Assistant's Energy page, chosen in the settings, never written.

Whatever is entered there, bills or a meter, in m³, kWh or another unit that the
Energy page takes for gas, is read from Home Assistant's long-term statistics.
It is shown in its own unit. A unit that cannot be converted is still compared
with itself: the shares do not depend on the unit.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
import math
from typing import Any, NamedTuple

from homeassistant.core import HomeAssistant
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter, VolumeConverter
import probatio as vol

from . import gas

SOURCE, ENABLED, FACTOR, DATES = 'gas_statistic', 'gas_enabled', 'gas_kwh_per_m3', 'gas_dates'
COMPANION, KIND = 'gas_companion_statistic', 'gas_kind'
DEFAULTS = {ENABLED: True, FACTOR: gas.KWH_PER_M3, KIND: gas.KINDS[0], DATES: gas.DATES[0]}
UNKNOWN = '–'  # the same in every language
READ_DAYS = 800  # two winters and the summer between them
UNITS = {'energy': 'kWh', 'volume': 'm³'}  # Home Assistant converts to these
CONVERTERS = {'energy': EnergyConverter, 'volume': VolumeConverter}


class Source(NamedTuple):
    statistic: str
    cost: str | None
    name: str


class Statistic(NamedTuple):
    kind: str | None
    unit: str
    name: str


async def sources(hass: HomeAssistant) -> list[Source]:
    """Gas sources of the Energy page."""
    if 'energy' not in hass.config.components or 'recorder' not in hass.config.components:
        return []
    from homeassistant.components.energy.data import async_get_manager

    data = (await async_get_manager(hass)).data or {}
    calculated = hass.data.get('energy', {}).get('cost_sensors', {})
    found = []
    # Core 2027.1 stores resource-tagged sources. The old WebSocket format
    # remains temporarily supported but is no longer the internal format.
    tagged = 'sources' in data
    for item in data.get('sources' if tagged else 'energy_sources', []):
        statistic = item.get('stat_energy_from')
        is_gas = (
            (item.get('resource') == 'gas' and item.get('type') == 'meter') if tagged else item.get('type') == 'gas'
        )
        if not is_gas or not statistic:
            continue
        state = hass.states.get(statistic)
        name = item.get('name') or (state.name if state is not None else statistic)
        # With a price instead of a cost, the Energy page has its own sensor for the money.
        found.append(Source(statistic, item.get('stat_cost') or calculated.get(statistic), name))
    # Imported statistics have no state entity, but their Recorder metadata
    # usually contains the integration's real name. Keep explicit Energy-page
    # names first, then entity names, then the metadata; preserve the id for selection.
    unnamed = {source.statistic for source in found if source.name == source.statistic}
    if unnamed:
        from homeassistant.components.recorder import get_instance

        try:
            labels = await get_instance(hass).async_add_executor_job(_source_names, hass, unnamed)
        except (RuntimeError, OSError, KeyError):
            labels = {}
        found = [source._replace(name=labels.get(source.statistic, source.name)) for source in found]
    counts = Counter(source.name for source in found)
    return [
        source._replace(name=f'{source.name} · {source.statistic}') if counts[source.name] > 1 else source
        for source in found
    ]


def _source_names(hass, ids):
    """Runs in the Recorder thread. Only names are read; no readings are changed."""
    from homeassistant.components.recorder.statistics import get_metadata

    try:
        metadata = get_metadata(hass, statistic_ids=ids)
    except (RuntimeError, OSError):
        return {}  # the Energy source id is still usable while Recorder is unavailable
    result = {}
    for statistic, (_number, meta) in metadata.items():
        name, unit = meta.get('name'), meta.get('unit_of_measurement')
        if isinstance(name, str) and name.strip() and name != statistic:
            result[statistic] = name
        elif isinstance(unit, str) and unit:
            language = getattr(hass.config, 'language', 'en') or 'en'
            base = 'Doğal gaz tüketimi' if language.startswith('tr') else 'Gas consumption'
            result[statistic] = f'{base} ({unit})'
    return result


def pick(options, known: list[Source]) -> Source | None:
    """The chosen source, else the only one."""
    if not options.get(ENABLED, DEFAULTS[ENABLED]):
        return None
    wanted = options.get(SOURCE)
    if wanted:
        return next((source for source in known if source.statistic == wanted), None)
    return known[0] if len(known) == 1 else None


def why_none(options, known: list[Source]) -> str:
    if not options.get(ENABLED, DEFAULTS[ENABLED]):
        return 'off'
    if not known:
        return 'no_source'
    return 'gone' if options.get(SOURCE) else 'choose'


async def read(hass: HomeAssistant, options) -> dict[str, Any]:
    """{'status', 'name', 'unit', 'per_kwh', 'converted', 'currency', 'factor', 'periods'}.

    ``unit`` is the source's own, ``per_kwh`` how many of it are 1 kWh. Not
    ``converted``: the amounts of the periods are in the own unit, whatever it is.
    """
    known = await sources(hass)
    source = pick(options, known)
    factor = float(options.get(FACTOR, DEFAULTS[FACTOR]))
    if source is None:
        return {'status': why_none(options, known), 'factor': factor, 'periods': []}
    from homeassistant.components.recorder import get_instance

    now = dt_util.now()
    companion = options.get(COMPANION)
    rows, about = await get_instance(hass).async_add_executor_job(_statistics, hass, source, now, companion)
    result = {
        'status': 'ready',
        'name': source.name,
        'factor': factor,
        'currency': hass.config.currency,
        'periods': [],
    }
    if source.statistic not in about:
        return {**result, 'status': 'empty'}
    kind, unit, _name = about[source.statistic]
    if kind is None:
        factor = 1.0
    daily = _per_day(rows.get(source.statistic, []))
    costs = _per_day(rows.get(source.cost, [])) if source.cost else {}
    result.update(unit=unit, kind=kind, per_kwh=_per_kwh(kind, unit, factor), converted=kind is not None)
    if kind == 'volume':
        result['per_m3'] = VolumeConverter.convert(1.0, 'm³', unit)
    args = (daily, costs, kind == 'volume', factor, now.date(), options.get(DATES, DEFAULTS[DATES]))
    records = options.get(KIND, DEFAULTS[KIND])
    if companion and _compatible(source, companion, about):
        other = _per_day(rows.get(companion, []))
        result['periods'] = gas.paired_periods(*args, companion=other, kind=records)
        result['companion'] = {
            'name': about[companion].name,
            'status': 'measured' if result['periods'] and all(p.exact for p in result['periods']) else 'partial',
        }
        # Derived heat estimates are in kWh; express them in a volume unit
        # using the weighted energy/volume ratio of the data actually used.
        if kind == 'volume' and result['periods']:
            volume = sum(period.m3 for period in result['periods'])
            energy = sum(period.kwh for period in result['periods'])
            if energy > 0:
                result['per_kwh'] = VolumeConverter.convert(volume / energy, 'm³', unit)
    else:
        result['periods'] = gas.periods(*args, kind=records)
        if companion:
            result['companion'] = {'status': 'unavailable', 'name': companion}
    if not result['periods']:
        result['status'] = 'empty'
    return result


def _metadata(hass: HomeAssistant, ids=None) -> dict[str, Statistic]:
    """Runs in the Recorder thread. Only cumulative, convertible energy/volume can be paired."""
    from homeassistant.components.recorder.statistics import get_metadata

    found = {}
    metadata = get_metadata(hass, statistic_ids=ids) if ids is not None else get_metadata(hass, statistic_type='sum')
    for statistic, (_number, meta) in metadata.items():
        if not meta.get('has_sum'):
            continue
        unit, kind = meta.get('unit_of_measurement') or '', meta.get('unit_class')
        if kind not in CONVERTERS or unit not in CONVERTERS[kind].VALID_UNITS:
            # Imported statistics may name only their unit.
            kind = next((key for key, converter in CONVERTERS.items() if unit in converter.VALID_UNITS), None)
        found[statistic] = Statistic(kind, unit, meta.get('name') or statistic)
    return found


async def _known_statistics(hass: HomeAssistant) -> dict[str, Statistic]:
    if 'recorder' not in hass.config.components:
        return {}
    from homeassistant.components.recorder import get_instance

    return await get_instance(hass).async_add_executor_job(_metadata, hass)


def _compatible(source: Source, companion: str, about: dict[str, Statistic]) -> bool:
    primary, other = about.get(source.statistic), about.get(companion)
    if companion in (source.statistic, source.cost) or primary is None or other is None:
        return False
    return primary.kind in CONVERTERS and other.kind in CONVERTERS and primary.kind != other.kind


def _statistics(hass: HomeAssistant, source: Source, now: datetime, companion=None):
    """Read all selected statistics in one Recorder call over the same local-day range."""
    from homeassistant.components.recorder.statistics import statistics_during_period

    ids = {statistic for statistic in (source.statistic, source.cost, companion) if statistic}
    about = _metadata(hass, ids)
    if companion and not _compatible(source, companion, about):
        ids.discard(companion)
        ids.add(source.statistic)
        if source.cost:
            ids.add(source.cost)
    start = dt_util.start_of_local_day(now - timedelta(days=READ_DAYS))
    return statistics_during_period(hass, start, None, ids, 'day', UNITS, {'change'}), about


def _per_kwh(kind: str | None, unit: str, factor: float) -> float:
    if kind is None:
        return 1.0
    converter = VolumeConverter if kind == 'volume' else EnergyConverter
    return converter.convert(1 / factor if kind == 'volume' else 1.0, UNITS[kind], unit)


def _per_day(rows) -> dict[date, float]:
    days: dict[date, float] = {}
    for row in rows:
        change = row.get('change')
        if type(change) in (int, float) and math.isfinite(change):
            day = dt_util.as_local(dt_util.utc_from_timestamp(row['start'])).date()
            days[day] = days.get(day, 0.0) + change
    return days


# ---- settings ----


async def form(hass: HomeAssistant, options) -> vol.Schema:
    available = await sources(hass)
    known = {source.statistic: source.name for source in available}
    chosen = options.get(SOURCE)
    if chosen and chosen not in known:
        known[chosen] = chosen  # removed from the Energy page; stays visible until another one is chosen
    fields: dict[Any, Any] = {vol.Required(ENABLED, default=options.get(ENABLED, DEFAULTS[ENABLED])): bool}
    # Shown without a source too: its text tells where to add one.
    fields[vol.Optional(SOURCE, description={'suggested_value': chosen})] = selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[selector.SelectOptionDict(value=key, label=name) for key, name in known.items()],
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )
    # The paired statistic need not appear in Energy (adding both there would
    # count the same gas twice). The owner explicitly chooses the same gas.
    all_stats = await _known_statistics(hass)
    primary = pick(options, available)
    costs = {source.cost for source in available}
    companions = {
        statistic: f'{meta.name} ({meta.unit}) · {statistic}'
        for statistic, meta in all_stats.items()
        if meta.kind in CONVERTERS
        and statistic not in costs
        and (primary is None or len(available) > 1 or _compatible(primary, statistic, all_stats))
    }
    paired = options.get(COMPANION)
    if paired and paired not in companions:
        companions[paired] = paired
    fields[vol.Optional(COMPANION, description={'suggested_value': paired})] = selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[selector.SelectOptionDict(value=key, label=name) for key, name in sorted(companions.items())],
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )
    fields[vol.Required(KIND, default=options.get(KIND, DEFAULTS[KIND]))] = selector.SelectSelector(
        selector.SelectSelectorConfig(options=list(gas.KINDS), translation_key='gas_kind')
    )
    fields[vol.Required(DATES, default=options.get(DATES, DEFAULTS[DATES]))] = selector.SelectSelector(
        selector.SelectSelectorConfig(options=list(gas.DATES), translation_key='gas_dates')
    )
    low, high = gas.FACTOR_LIMITS
    fields[vol.Required(FACTOR, default=options.get(FACTOR, DEFAULTS[FACTOR]))] = selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=low, max=high, step=0.01, unit_of_measurement='kWh/m³', mode=selector.NumberSelectorMode.BOX
        )
    )
    return vol.Schema(fields)


def merged(options, user_input) -> dict[str, Any]:
    """The options with the answers of the form; what is not chosen is not stored."""
    kept = {key: value for key, value in options.items() if key not in (SOURCE, COMPANION, *DEFAULTS)}
    answers = {key: value for key, value in user_input.items() if value not in (None, '')}
    return {**kept, **{key: value for key, value in answers.items() if value != DEFAULTS.get(key)}}


async def errors(hass: HomeAssistant, options) -> dict[str, str]:
    paired = options.get(COMPANION)
    if not paired or not options.get(ENABLED, DEFAULTS[ENABLED]):
        return {}
    source = pick(options, await sources(hass))
    if source is None or not _compatible(source, paired, await _known_statistics(hass)):
        return {COMPANION: 'invalid_gas_companion'}
    return {}


async def in_use(hass: HomeAssistant, options) -> str:
    """Name of the source in use, chosen or automatic."""
    source = pick(options, await sources(hass))
    return source.name if source is not None else UNKNOWN
