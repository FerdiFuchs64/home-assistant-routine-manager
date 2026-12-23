"""Per-routine completion buttons for Routine Manager."""

from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo

from .const import DOMAIN
from .sensor import SIGNAL_ROUTINES_UPDATED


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
                entity = RoutineCompleteButton(hass, entry, routine)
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


class RoutineCompleteButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_icon = "mdi:check-circle-outline"

    def __init__(self, hass, entry, routine):
        self._hass = hass
        self._routine_id = routine["id"]
        self._attr_unique_id = f"{routine['id']}_complete"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Routine Manager",
            manufacturer="Routine Manager",
        )
        self.update_routine(routine)

    def update_routine(self, routine):
        self._attr_name = f"{routine['name']} erledigen"
        self._attr_available = routine.get("active", True)

    async def async_press(self):
        await self._hass.services.async_call(
            DOMAIN,
            "complete_routine",
            {"routine_id": self._routine_id, "force": False},
            blocking=True,
        )
