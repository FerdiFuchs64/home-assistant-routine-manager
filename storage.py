from homeassistant.helpers.storage import Store

from .const import DOMAIN


# Standardwerte für neue Routinen und die Migration bestehender Routinen.
ROUTINE_DEFAULTS = {
    "time": "09:00",
    "duration_minutes": 30,
    "reminder_enabled": True,
    "reminder_minutes": 30,
    "icon": "mdi:calendar-clock",
    "show_end_time": False,
}


class RoutineStorage:
    def __init__(self, hass):
        self.hass = hass
        self.store = Store(
            hass,
            1,
            f"{DOMAIN}.json"
        )
        self.data = {"routines": []}

    async def async_load(self):
        stored = await self.store.async_load()

        if stored:
            self.data = stored

        # Bestehende Routinen behalten ihre bisherigen Daten.
        # Fehlende neue Felder werden mit Standardwerten ergänzt.
        migrated = False

        for routine in self.data.get("routines", []):
            for key, value in ROUTINE_DEFAULTS.items():
                if key not in routine:
                    routine[key] = value
                    migrated = True

        if migrated:
            await self.async_save()

    async def async_save(self):
        await self.store.async_save(self.data)

    def get_routines(self):
        return self.data["routines"]

    async def add_routine(self, routine):
        self.data["routines"].append(routine)
        await self.async_save()

    async def update_routine(self, routine_id, changes):
        for routine in self.data["routines"]:
            if routine["id"] == routine_id:
                routine.update(changes)
                await self.async_save()
                return True

        return False

    async def delete_routine(self, routine_id):
        original = len(self.data["routines"])

        self.data["routines"] = [
            routine
            for routine in self.data["routines"]
            if routine["id"] != routine_id
        ]

        if len(self.data["routines"]) != original:
            await self.async_save()
            return True

        return False
