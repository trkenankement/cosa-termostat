"""Physical child lock is deliberately read only."""

from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.const import EntityCategory
from .entity import CosaEntity
from .protocol_core import protocol as p

PARALLEL_UPDATES = 0  # nothing is polled


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [
            CosaBinary(entry, *x)
            for x in (
                ('child_lock', 'Child lock', None, False),
                ('window_detected', 'Window detected', None, False),
                ('ventilation_active', 'Ventilation active', None, False),
                ('heating', 'Heating active', None, False),
                ('connected', 'Connected', BinarySensorDeviceClass.CONNECTIVITY, True),
                ('thermostat_link', 'Thermostat link', BinarySensorDeviceClass.CONNECTIVITY, True),
                ('pending', 'Last setting not confirmed', BinarySensorDeviceClass.PROBLEM, True),
            )
        ]
    )


class CosaBinary(CosaEntity, BinarySensorEntity):
    def __init__(self, entry, key, name, device_class, diagnostic):
        super().__init__(entry, key, name)
        self.key = key
        self._attr_device_class = device_class
        if diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self):
        if self.key == 'connected':
            return self.runtime.controller.session is not None and not self.runtime.closed
        if self.key == 'pending':
            return self.runtime.controller.review_required
        if self.key == 'thermostat_link':
            return self._link()
        s = self.snap
        if s is None:
            return None
        if self.key == 'child_lock':
            return s.child_lock
        if self.key == 'window_detected':
            return s.open_window_state
        if self.key == 'ventilation_active':
            return s.mode == 'ventilation'
        if self.key == 'heating':
            return self.runtime.controller.live.health.get('combiState') == 'on'
        return None

    def _link(self):
        """Whether the control unit hears the thermostat. Without that there is no
        other state, so this one does not wait for it."""
        if self.runtime.controller.session is None:
            return None
        state = self.runtime.controller.live.health.get('pairState')
        return True if state in p.PAIRED else False if state in p.UNPAIRED else None

    @property
    def available(self):
        if self.runtime.closed:
            return False
        if self.key in ('connected', 'pending'):
            return True
        if self.key == 'thermostat_link':
            return self.runtime.controller.session is not None
        return self.snap is not None
