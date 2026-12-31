"""Home Assistant lifecycle for COSA Termostat."""

from __future__ import annotations

from datetime import timedelta
import errno
from typing import TYPE_CHECKING

from .const import DOMAIN, PLATFORMS

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


try:  # the pure protocol/flow modules are also imported without HA (tests, tools)
    from homeassistant.helpers import config_validation as cv
except ImportError:  # pragma: no cover
    cv = None

# Set up from the UI only. Protocol tools can run without Home Assistant.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN) if cv is not None else None


async def async_setup(hass, config):
    # panel.py reads manifest.json at import: import it off the event loop.
    import importlib

    panel = await hass.async_add_executor_job(importlib.import_module, f'{__name__}.panel')
    await panel.setup(hass)
    await panel.show_panel(hass)
    return True


def setup_failure(err: BaseException) -> str:
    """Translation key for a failed entry setup; no private details in the text."""
    from .device_store import StoreError
    from .private import EntryStoreError

    if isinstance(err, (StoreError, EntryStoreError)):
        return 'store_invalid'
    if isinstance(err, OSError) and err.errno == errno.EADDRINUSE:
        return 'port_in_use'
    if isinstance(err, OSError) and err.errno == errno.EADDRNOTAVAIL:
        return 'listen_address_unavailable'
    return 'setup_failed'


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    from .panel import show_panel

    await show_panel(hass)
    runtime = await _open_runtime(hass, entry)
    entry.runtime_data = runtime
    runtime.on_listener_failed = lambda: listener_failed(hass, entry)
    runtime.create_task = lambda coro, name: entry.async_create_task(hass, coro, name)
    # Everything after the listeners are bound runs under one cleanup, so a
    # failed setup never leaves 8883/53/80 bound for HA's retry.
    platforms_loaded = False
    try:
        await _attach_helpers(hass, entry, runtime)
        await hass.config_entries.async_forward_entry_setups(entry, list(PLATFORMS))
        platforms_loaded = True
        hass.data[DOMAIN]['entries'][entry.entry_id] = runtime
        _close_at_shutdown(hass, entry, runtime)
        # Listening again: a notice from an earlier listener failure is resolved.
        from homeassistant.helpers import issue_registry as ir

        ir.async_delete_issue(hass, DOMAIN, 'listener_stopped_' + entry.entry_id)
    except BaseException:
        try:
            if platforms_loaded:
                await hass.config_entries.async_unload_platforms(entry, list(PLATFORMS))
        finally:
            hass.data[DOMAIN]['entries'].pop(entry.entry_id, None)
            _remove_issues(runtime)
            await runtime.close()
        raise
    return True


async def _open_runtime(hass, entry):
    """Read the stored entry and start listening, or tell the owner why not."""
    from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
    from homeassistant.helpers import issue_registry as ir
    from .ha_runtime import create_runtime

    try:
        runtime = await create_runtime(
            hass.config.config_dir, entry.data, hass.async_add_executor_job, hass.config.time_zone
        )
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as err:
        # The stored HA address is no longer on this host (backup restored on
        # another machine, DHCP change): point the owner to Reconfigure.
        listen_address_issue(hass, entry, isinstance(err, OSError) and err.errno == errno.EADDRNOTAVAIL)
        reason = setup_failure(err)
        if reason != 'store_invalid':
            raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key=reason) from None
        if await store_permissions_issue(hass, entry):
            # Only the owner or mode is wrong: Repairs offers to fix it.
            raise ConfigEntryError(translation_domain=DOMAIN, translation_key='store_permissions') from None
        # Retrying cannot repair a damaged or unreadable private store.
        raise ConfigEntryError(translation_domain=DOMAIN, translation_key=reason) from None
    listen_address_issue(hass, entry, False)
    ir.async_delete_issue(hass, DOMAIN, 'store_permissions_' + entry.entry_id)
    return runtime


async def _attach_helpers(hass, entry, runtime):
    """Statistics, notices, flow advice and program control, with their timers."""
    from . import clock_health, flow_ha, statistics_ha
    from homeassistant.util import dt as dt_util
    from .templates import Templates

    runtime.local_now = dt_util.now
    runtime.templates = Templates(hass, entry.entry_id)
    await statistics_ha.attach(hass, entry, runtime)
    if runtime.auto is not None and hasattr(runtime.backend, 'outdoor_temperature'):
        runtime.backend.outdoor_temperature = lambda: outdoor_temperature(hass, entry)
    clock_tick, runtime.clock_issue_remove = clock_health.attach(hass, entry, runtime)
    runtime.service_issue_remove = service_issue(hass, entry, runtime)
    runtime.flow_advisor = await flow_ha.attach(hass, entry, runtime)
    control = await _program_control(hass, entry, runtime)
    _start_timers(hass, runtime, control, clock_tick)


async def _program_control(hass, entry, runtime):
    """Manual hold and program run by HA; only for entries that start by themselves."""
    if runtime.auto is None:
        return None
    from homeassistant.helpers.storage import Store
    from .local_control import LocalControl

    control = runtime.local_control = LocalControl(runtime, entry)
    await control.attach(Store(hass, 1, f'cosa_termostat_guard.{entry.entry_id}', private=True, atomic_writes=True))
    return control


def _start_timers(hass, runtime, control, clock_tick):
    from homeassistant.core import callback
    from homeassistant.helpers.event import async_track_time_interval
    from homeassistant.util import dt as dt_util
    from . import statistics_ha
    from .flow_ha import TICK

    advisor = runtime.flow_advisor

    @callback
    def update_entities(now):
        runtime.refresh(now)
        statistics_ha.tick(runtime)
        statistics_ha.refresh_summary(runtime)
        clock_tick()
        if advisor is not None and advisor.is_waiting():
            hass.async_create_task(advisor.tick(write=False), 'cosa_termostat first flow advice')

    async def control_tick(_now):
        await control.tick(dt_util.now())

    async def flow_tick(_now):
        await advisor.tick()

    runtime.remove_tick = async_track_time_interval(hass, update_entities, timedelta(seconds=1))
    if control is not None:
        runtime.remove_control_tick = async_track_time_interval(hass, control_tick, timedelta(seconds=20))
    if advisor is not None:
        runtime.remove_flow_tick = async_track_time_interval(hass, flow_tick, timedelta(seconds=TICK))


def _close_at_shutdown(hass, entry, runtime):
    """HA stop does not unload entries: save statistics and device state then."""
    from homeassistant.const import EVENT_HOMEASSISTANT_STOP
    from homeassistant.core import callback
    from . import statistics_ha

    stop_listener = None

    async def on_stop(_event):
        nonlocal stop_listener
        stop_listener = None  # a fired once-listener must not be removed again
        try:
            await statistics_ha.close(runtime)
        finally:
            await runtime.close()

    stop_listener = hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, on_stop)

    @callback
    def remove_stop_listener():
        if stop_listener is not None:
            stop_listener()

    entry.async_on_unload(remove_stop_listener)


def _remove_issues(runtime):
    for name in ('clock_issue_remove', 'service_issue_remove'):
        remove = getattr(runtime, name)
        if remove is not None:
            remove()


async def store_permissions_issue(hass, entry) -> bool:
    """Fixable Repairs issue when the private store only has a wrong owner or mode.

    That happens when a backup is restored under another user id or the files
    were copied with open permissions. True when the issue was raised.
    """
    token = entry.data.get('storage')
    if not token:
        return False
    from .private import entry_permissions

    try:
        state = await hass.async_add_executor_job(entry_permissions, hass.config.config_dir, token)
    except Exception:  # never hide the original setup error behind a check failure
        return False
    if state != 'fixable':
        return False
    from homeassistant.helpers import issue_registry as ir

    ir.async_create_issue(
        hass,
        DOMAIN,
        'store_permissions_' + entry.entry_id,
        is_fixable=True,
        severity=ir.IssueSeverity.ERROR,
        translation_key='store_permissions',
        data={'entry_id': entry.entry_id},
    )
    return True


def listen_address_issue(hass, entry, unavailable):
    """Repairs issue while the stored HA listen address is not on this host."""
    from homeassistant.helpers import issue_registry as ir

    issue_id = 'listen_address_' + entry.entry_id
    if not unavailable:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key='listen_address_unavailable',
    )


LISTENER_RELOAD_AFTER = 300  # s; at most one automatic reload per entry in this time


def listener_failed(hass, entry):
    """The MQTT listener stopped for good: show a Repairs notice and reload.

    Without this the entry stays loaded while the device can never connect
    again. A listener that fails again soon after the reload is not reloaded
    in a loop: the notice stays until the owner reloads or restarts.
    """
    from time import monotonic
    from homeassistant.helpers import issue_registry as ir

    ir.async_create_issue(
        hass,
        DOMAIN,
        'listener_stopped_' + entry.entry_id,
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key='listener_stopped',
    )
    reloads = hass.data.setdefault(DOMAIN, {}).setdefault('listener_reloads', {})
    last, now = reloads.get(entry.entry_id), monotonic()
    if last is None or now - last >= LISTENER_RELOAD_AFTER:
        reloads[entry.entry_id] = now
        hass.config_entries.async_schedule_reload(entry.entry_id)


def service_issue(hass, entry, runtime):
    """Repairs issue when an enabled DNS/clock helper could not bind its port.

    MQTT keeps running; without the helper the device cannot resolve or get
    its clock from HA. Returns the remover (None when no helper is enabled).
    """
    services = runtime.services
    if services is None:
        return None
    from homeassistant.helpers import issue_registry as ir

    status = services.status
    failed = [name for name in ('dns', 'clock') if status.get(f'{name}_error')]
    issue_id = 'service_port_' + entry.entry_id
    if not failed:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return None
    ports = ', '.join({'dns': '53', 'clock': '80'}[name] for name in failed)
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key='service_port_busy',
        translation_placeholders={'ports': ports},
    )
    return lambda: ir.async_delete_issue(hass, DOMAIN, issue_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, list(PLATFORMS)):
        return False
    if (sending := hass.data.get(DOMAIN, {}).get('wifi_setup', {}).get(entry.entry_id)) is not None:
        sending.cancel()  # Wi-Fi setup started in the options dialog
    from . import statistics_ha

    try:
        hass.data[DOMAIN]['entries'].pop(entry.entry_id, None)
        await entry.runtime_data.templates.close()
        _remove_issues(entry.runtime_data)
    finally:
        # Same order as the stop handler: statistics first, then the runtime.
        try:
            await statistics_ha.close(entry.runtime_data)
        finally:
            await entry.runtime_data.close()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Entry deleted (after unload): drop its stores and private directory.

    Failures are logged only; HA has already removed the entry.
    """
    import logging
    from homeassistant.helpers.storage import Store

    if DOMAIN in hass.data:
        from .panel import hide_panel_after_last

        await hide_panel_after_last(hass)
    log = logging.getLogger(__name__)
    for key in ('cosa_termostat_flow', 'cosa_termostat_stats', 'cosa_termostat_guard', 'cosa_termostat_templates'):
        try:
            await Store(hass, 1, f'{key}.{entry.entry_id}', private=True).async_remove()
        except Exception:
            log.warning('COSA Termostat: %s storage not removed', key)
    from . import statistics_archive

    try:
        await statistics_archive.remove(hass, entry.entry_id)
    except Exception:
        log.warning('COSA Termostat: statistics of finished months not removed')
    from homeassistant.helpers import issue_registry as ir

    for issue in (
        'listen_address_',
        'flow_storage_',
        'guard_storage_',
        'statistics_clock_',
        'listener_stopped_',
        'store_permissions_',
    ):
        ir.async_delete_issue(hass, DOMAIN, issue + entry.entry_id)
    token = entry.data.get('storage')
    if token:
        from .private import remove_entry_directory

        try:
            await hass.async_add_executor_job(remove_entry_directory, hass.config.config_dir, token)
        except Exception:
            log.warning(
                'COSA Termostat: private entry directory not removed; delete it under .storage/cosa_termostat by hand'
            )


def outdoor_temperature(hass, entry):
    """Outdoor temperature in C for the device's weather answer.

    Same source as the flow advisor and the statistics (``outdoor.pick_source``)
    and the same reading (``outdoor.read_state``). Lenient on purpose about the
    age of the value and about a sensor without a unit (counted as Celsius).
    """
    from . import outdoor

    wanted = entry.options.get('outdoor_entity')
    state = outdoor.pick_source(wanted, hass.states.get, [] if wanted else hass.states.async_all('weather'))
    if state is None:
        return None
    return outdoor.read_state(
        state.domain,
        state.state,
        state.attributes,
        default_unit=outdoor.CELSIUS,
        ha_unit=hass.config.units.temperature_unit,
    )
