from homeassistant.components.switch import SwitchEntity
from .entity import CosaEntity

PARALLEL_UPDATES = 0  # the controller sends one command at a time


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([WindowDetection(entry), LearningPause(entry)])


class WindowDetection(CosaEntity, SwitchEntity):
    def __init__(self, entry):
        super().__init__(entry, 'window_detection', 'Automatic window detection')

    @property
    def is_on(self):
        return self.snap.open_window_enabled if self.snap else None

    async def async_turn_on(self, **kwargs):
        await self.command('window_detection', enabled=True)

    async def async_turn_off(self, **kwargs):
        await self.command('window_detection', enabled=False)


class LearningPause(CosaEntity, SwitchEntity):
    """A local entry option. Never sends a command to the thermostat."""

    def __init__(self, entry):
        super().__init__(entry, 'learning_paused', 'Pause learning')
        self.entry = entry

    @property
    def available(self):
        return not self.runtime.closed

    @property
    def is_on(self):
        return self.entry.options.get('learning_paused', False)

    def _set(self, value):
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, 'learning_paused': value}
        )
        advisor = self.runtime.flow_advisor
        if advisor:
            advisor.trim.reset()
            advisor.bound.reset()
        stats = self.runtime.statistics
        if stats:
            if stats.warming:
                stats.thermal.finish(stats.warming, 'interrupted')
            stats.warming = None
            stats.thermal.pause(value)
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs):
        self._set(True)

    async def async_turn_off(self, **kwargs):
        self._set(False)
