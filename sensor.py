"""Per-routine sensors for Routine Manager."""

from datetime import date

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo

from .const import DOMAIN

SIGNAL_ROUTINES_UPDATED = f"{DOMAIN}_routines_updated"


def _status(routine):
    if not routine.get("active", True):
        return "Deaktiviert"
    due = date.fromisoformat(routine["next_due"])
    today = date.today()
    if due < today:
        return "Überfällig"
    if due == today:
        return "Heute fällig"
    return "Demnächst"


async def async_setup_entry(hass, entry, async_add_entities):
    storage = hass.data[DOMAIN][entry.entry_id]
    entities = {}

    def add_or_update():
        routines = {r["id"]: r for r in storage.get_routines()}
        new_entities = []
        for routine_id, routine in routines.items():
            if routine_id in entities:
                entities[routine_id].update_routine(routine)
            else:
                entity = RoutineStatusSensor(entry, routine)
                entities[routine_id] = entity
                new_entities.append(entity)
        if new_entities:
            async_add_entities(new_entities)
        for routine_id in set(entities) - set(routines):
            entity = entities.pop(routine_id)
            hass.async_create_task(entity.async_remove())

    add_or_update()

    async def handle_update():
        add_or_update()

    entry.async_on_unload(
        async_dispatcher_connect(hass, SIGNAL_ROUTINES_UPDATED, handle_update)
    )


class RoutineStatusSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry, routine):
        self._entry = entry
        self._routine_id = routine["id"]
        self._attr_unique_id = f"{routine['id']}_status"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Routine Manager",
            manufacturer="Routine Manager",
        )
        self.update_routine(routine)

    def update_routine(self, routine):
        self._routine = dict(routine)
        self._attr_name = routine["name"]
        self._attr_native_value = _status(routine)
        self._attr_icon = routine.get("icon", "mdi:calendar-clock")
        due = date.fromisoformat(routine["next_due"])
        self._attr_extra_state_attributes = {
            "routine_id": routine["id"],
            "next_due": routine["next_due"],
            "time": routine.get("time", "09:00"),
            "category": routine.get("category", "Sonstiges"),
            "interval_days": routine.get("interval_days"),
            "days_until_due": (due - date.today()).days,
            "duration_minutes": routine.get("duration_minutes", 30),
            "last_completed": routine.get("last_completed"),
            "active": routine.get("active", True),
        }
        if self.hass:
            self.async_write_ha_state()
