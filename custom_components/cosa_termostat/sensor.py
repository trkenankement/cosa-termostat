"""Validated telemetry and read-only summaries; never expose raw identities or schedule.

Unavailable means the thermostat cannot be reached. A value that does not exist
right now (no program running, no heating yet today) is unknown.
"""

from homeassistant.components.sensor import RestoreSensor, SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    UnitOfTemperature,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfTime,
)
from homeassistant.core import callback

from .control_panel import next_change
from .entity import CosaEntity
from .protocol_core import protocol as p

PARALLEL_UPDATES = 0  # nothing is polled


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [
            CosaSensor(entry, *x)
            for x in (
                (
                    'temperature',
                    'Room temperature',
                    SensorDeviceClass.TEMPERATURE,
                    UnitOfTemperature.CELSIUS,
                    SensorStateClass.MEASUREMENT,
                ),
                ('humidity', 'Humidity', SensorDeviceClass.HUMIDITY, PERCENTAGE, SensorStateClass.MEASUREMENT),
                (
                    'rssi',
                    'Signal strength',
                    SensorDeviceClass.SIGNAL_STRENGTH,
                    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
                    SensorStateClass.MEASUREMENT,
                ),
                ('powerSource', 'Power source', None, None, None),
                ('mode', 'Operating mode', None, None, None),
            )
        ]
        + (
            [DeviceClockSensor(entry, 'time_source'), DeviceClockSensor(entry, 'clock_offset')]
            if entry.runtime_data.auto is not None
            else []
        )
        + [BatterySensor(entry, key) for key in BATTERY]
        + [ProgramChangeSensor(entry), VentilationEndSensor(entry), FlowSensor(entry)]
        + [SummarySensor(entry, key) for key in SUMMARY_KEYS]
    )


SUMMARY_KEYS = ('heating_today', 'heating_month', 'room_mean_24h', 'heating_starts_today', 'heating_cycle_today')


BATTERY = {
    'battery': ('batteryChargeRatio', SensorDeviceClass.BATTERY, PERCENTAGE, 0),
    'battery_voltage': ('batteryVoltage', SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT, 1),
}


ENUMS = {
    'mode': p.READ_MODES,
    'powerSource': p.POWER_SOURCES,
}


class CosaSensor(CosaEntity, SensorEntity):
    def __init__(self, entry, key, name, device_class, unit, state_class):
        super().__init__(entry, key, name)
        self.key = key
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = state_class
        if key in ('rssi', 'powerSource'):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if key in ENUMS:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(ENUMS[key])

    @property
    def native_value(self):
        value = (self.snap.mode if self.snap else None) if self.key == 'mode' else self.runtime.sensor(self.key)
        # An enum sensor must never report a value outside its options.
        if self.key in ENUMS and value not in ENUMS[self.key]:
            return None
        return value


class BatterySensor(CosaEntity, RestoreSensor):
    """Battery of the thermostat: hours can pass between two reports, so the last one stays."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry, key):
        super().__init__(entry, key, key)
        self.source, self._attr_device_class, self._attr_native_unit_of_measurement, digits = BATTERY[key]
        self._attr_suggested_display_precision = digits

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if (last := await self.async_get_last_sensor_data()) is not None:
            self.runtime.restore_battery(self.source, last.native_value)

    @callback
    def async_entity_id_changed(self, old_entity_id):
        super().async_entity_id_changed(old_entity_id)

    @property
    def native_value(self):
        return self.runtime.battery(self.source)

    @property
    def available(self):
        return not self.runtime.closed


class DeviceClockSensor(CosaEntity, SensorEntity):
    """Device-reported time source and its clock offset to the HA clock."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    # A wrong clock is reported under Repairs; the values are only for looking into it.
    _attr_entity_registry_enabled_default = False

    def __init__(self, entry, key):
        super().__init__(entry, key, key)
        self.key = key
        if key == 'clock_offset':
            self._attr_native_unit_of_measurement = UnitOfTime.SECONDS
            self._attr_device_class = SensorDeviceClass.DURATION

    @property
    def native_value(self):
        source, offset = self.runtime.device_clock()
        return source if self.key == 'time_source' else offset

    @property
    def available(self):
        return self.runtime.controller.session is not None


class ProgramChangeSensor(CosaEntity, SensorEntity):
    """When the running weekly program changes the profile next."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, entry):
        super().__init__(entry, 'next_program_change', 'Next program change')

    @property
    def native_value(self):
        change = next_change(self.runtime, self.snap) if self.snap else None
        return None if change is None else self.runtime.slot_time(*change[:2])


class VentilationEndSensor(CosaEntity, SensorEntity):
    """When the thermostat goes back to heating by itself."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, entry):
        super().__init__(entry, 'ventilation_end', 'Ventilation end')

    @property
    def native_value(self):
        return self.runtime.ventilation_end()


class SummarySensor(CosaEntity, SensorEntity):
    """Derived from existing statistics, even when the thermostat is offline."""

    # Opt in: if enabled, HA Recorder can log the states normally. No state
    # class means no additional long-term statistical series. We never edit
    # the owner's Recorder include/exclude configuration.
    _attr_entity_registry_enabled_default = False
    _attr_state_class = None

    def __init__(self, entry, key):
        super().__init__(entry, key, key)
        self.index = SUMMARY_KEYS.index(key)
        if key == 'room_mean_24h':
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
            self._attr_suggested_display_precision = 1
        elif key != 'heating_starts_today':
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = UnitOfTime.SECONDS

    @property
    def native_value(self):
        return self.runtime.statistics_summary[self.index]

    @property
    def available(self):
        return not self.runtime.closed


OF_THE_MOMENT = (
    'flow',
    'recommended',
    'curve',
    'room_correction',
    'outdoor',
    'return_estimate',
    'condensing',
    'limit',
)


class FlowSensor(CosaEntity, SensorEntity):
    """Recommended boiler flow temperature; attributes show how it was built."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    # Explanatory values change every minute; keep them out of the recorder.
    _unrecorded_attributes = frozenset(
        {
            'calculated',
            'condensing',
            'curve',
            'limit',
            'method',
            'outdoor',
            'return_estimate',
            'room_correction',
            'trim',
            'manual',
            'boiler_set',
            'manual_delta',
            'advice',
            'cold_outdoor',
            'cold_from',
            'boiler_mode',
            'adequacy',
            'raise_to',
            'stale',
            'need',
        }
    )

    def __init__(self, entry):
        super().__init__(entry, 'flow_temperature', 'Flow temperature')

    @property
    def _report(self):
        return self.runtime.flow_report

    @property
    def native_value(self):
        return None if self._report is None else self._report['recommended']

    @property
    def extra_state_attributes(self):
        if self._report is None:
            return None
        if 'manual' in self._report:
            # Worked out once a day: the figures of one moment would be hours old.
            return {k: v for k, v in self._report.items() if k not in OF_THE_MOMENT}
        attributes = {k: v for k, v in self._report.items() if k not in ('flow', 'recommended')}
        # The value of this moment, although the boiler may not reach it.
        return {**attributes, 'calculated': self._report['flow']}
