from datetime import date, datetime, timedelta
import logging
from pathlib import Path
from uuid import uuid4

import voluptuous as vol

from homeassistant.components.frontend import (
    add_extra_js_url,
    remove_extra_js_url,
)
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    SupportsResponse,
)
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_change
from .notifications import RoutineNotificationScheduler
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .storage import RoutineStorage
from .caldav_sync import sync_routines


_LOGGER = logging.getLogger(__name__)

CARD_STATIC_URL = "/routine_manager"
CARD_URL = "/routine_manager/routine-manager-card-v15.js?v=1.2.0"
CARD_PATH = Path(__file__).parent / "www"
CARD_STATIC_REGISTERED = f"{DOMAIN}_card_static_registered"

async def async_register_card_resource(hass: HomeAssistant) -> None:
    """Register the card as a Lovelace resource in storage mode."""
    lovelace = hass.data.get("lovelace")
    resources = getattr(lovelace, "resources", None)
    if resources is None and isinstance(lovelace, dict):
        resources = lovelace.get("resources")

    if resources is not None and all(
        hasattr(resources, name)
        for name in ("async_get_info", "async_items", "async_create_item", "async_update_item")
    ):
        try:
            await resources.async_get_info()
            for item in resources.async_items():
                url = item.get("url", "")
                if url.split("?", 1)[0] == f"{CARD_STATIC_URL}/routine-manager-card-v15.js":
                    if url != CARD_URL or item.get("res_type") != "module":
                        await resources.async_update_item(
                            item["id"],
                            {"res_type": "module", "url": CARD_URL},
                        )
                    return
            await resources.async_create_item(
                {"res_type": "module", "url": CARD_URL}
            )
            return
        except (HomeAssistantError, RuntimeError, ValueError):
            # YAML resource mode is read-only. Fall back to the frontend module
            # loader when Home Assistant cannot write to the Lovelace resource store.
            _LOGGER.debug("Lovelace resource store is not writable; using extra module URL")

    # YAML dashboards and installations without a writable storage resource
    # collection use Home Assistant's global extra-module loader.
    add_extra_js_url(hass, CARD_URL)




# Home Assistant's time selector may return HH:MM:SS even when seconds are hidden.
# Accept both formats and normalize to HH:MM for storage and CalDAV.
TIME_SCHEMA = vol.All(
    vol.Match(r"^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?$"),
    lambda value: value[:5],
)

CREATE_SCHEMA = vol.Schema({
    vol.Required("name"): str,
    vol.Required("interval_days"): vol.All(
        int, vol.Range(min=1)
    ),
    vol.Required("start_date"): str,
    vol.Optional("category", default="Sonstiges"): str,
    vol.Optional("time", default="09:00"): TIME_SCHEMA,
    vol.Optional("duration_minutes", default=30): vol.All(
        int, vol.Range(min=1, max=1440)
    ),
    vol.Optional("reminder_enabled", default=True): bool,
    vol.Optional("reminder_minutes", default=30): vol.All(
        int, vol.Range(min=0, max=10080)
    ),
    vol.Optional("icon", default="mdi:calendar-clock"): str,
    vol.Optional("show_end_time", default=False): bool,
})

DELETE_SCHEMA = vol.Schema({
    vol.Required("routine_id"): str,
})

UPDATE_SCHEMA = vol.Schema({
    vol.Required("routine_id"): str,
    vol.Optional("name"): str,
    vol.Optional("category"): str,
    vol.Optional("interval_days"): vol.All(
        int, vol.Range(min=1)
    ),
    vol.Optional("start_date"): str,
    vol.Optional("time"): TIME_SCHEMA,
    vol.Optional("duration_minutes"): vol.All(
        int, vol.Range(min=1, max=1440)
    ),
    vol.Optional("reminder_enabled"): bool,
    vol.Optional("reminder_minutes"): vol.All(
        int, vol.Range(min=0, max=10080)
    ),
    vol.Optional("icon"): str,
    vol.Optional("show_end_time"): bool,
})

COMPLETE_SCHEMA = vol.Schema({
    vol.Required("routine_id"): str,
    vol.Optional("force", default=False): bool,
})

UPCOMING_SCHEMA = vol.Schema({
    vol.Optional("days", default=90): vol.All(
        int, vol.Range(min=1, max=3650)
    ),
})

SCHEDULE_SCHEMA = vol.Schema({
    vol.Optional("days", default=90): vol.All(
        int, vol.Range(min=1, max=3650)
    ),
})

SYNC_SCHEMA = vol.Schema({
    vol.Optional("days", default=90): vol.All(
        int, vol.Range(min=1, max=3650)
    ),
})


def get_routine_status(routine, today):
    """Calculate the current status of a routine."""

    if not routine["active"]:
        return "inactive"

    next_due = date.fromisoformat(routine["next_due"])

    if next_due < today:
        return "overdue"

    if next_due == today:
        return "due_today"

    return "upcoming"


def enrich_routine(routine, today):
    """Add calculated information to a routine."""

    result = dict(routine)

    next_due = date.fromisoformat(routine["next_due"])

    result["status"] = get_routine_status(routine, today)
    result["days_until_due"] = (next_due - today).days

    return result


async def async_setup(hass: HomeAssistant, config: dict):
    """Serve the bundled Lovelace card JavaScript."""
    if not hass.data.get(CARD_STATIC_REGISTERED):
        await hass.http.async_register_static_paths([
            StaticPathConfig(CARD_STATIC_URL, str(CARD_PATH), False)
        ])
        hass.data[CARD_STATIC_REGISTERED] = True
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
):
    # Load the custom card automatically so it is available in the dashboard
    # card picker without a manually configured Lovelace resource.
    await async_register_card_resource(hass)

    storage = RoutineStorage(hass)
    await storage.async_load()

    notification_scheduler = RoutineNotificationScheduler(hass, storage)
    await notification_scheduler.async_start()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][f"{entry.entry_id}_notifications"] = notification_scheduler
    hass.data[DOMAIN][entry.entry_id] = storage

    async def _async_sync_calendar(days=90):
        """Synchronize routine changes without interrupting storage operations."""
        try:
            routines = [
                dict(routine)
                for routine in storage.get_routines()
            ]
            return await hass.async_add_executor_job(
                sync_routines,
                entry.data,
                routines,
                days,
                hass.config.time_zone,
            )
        except Exception:
            _LOGGER.exception(
                "Automatische CalDAV-Synchronisierung fehlgeschlagen"
            )
            return None

    async def _scheduled_sync(now):
        """Run the regular daily calendar synchronization."""
        await _async_sync_calendar()

    unsubscribe_sync = async_track_time_change(
        hass,
        _scheduled_sync,
        hour=3,
        minute=0,
        second=0,
    )
    hass.data[DOMAIN][f"{entry.entry_id}_sync_unsub"] = unsubscribe_sync

    async def create_routine(call: ServiceCall):
        try:
            start_date = date.fromisoformat(
                call.data["start_date"]
            )
        except ValueError as err:
            raise HomeAssistantError(
                "Ungültiges Datum"
            ) from err

        routine = {
            "id": str(uuid4()),            "name": call.data["name"],
            "category": call.data["category"],
            "interval_days": call.data["interval_days"],
            "start_date": start_date.isoformat(),
            "next_due": start_date.isoformat(),
            "time": call.data["time"],
            "duration_minutes": call.data["duration_minutes"],
            "reminder_enabled": call.data["reminder_enabled"],
            "reminder_minutes": call.data["reminder_minutes"],
            "icon": call.data["icon"],
            "show_end_time": call.data["show_end_time"],
            "last_completed": None,
            "last_completed_for": None,
            "active": True,
            "created_at": dt_util.now().isoformat(),
        }

        await storage.add_routine(routine)
        await notification_scheduler.async_reschedule()
        sync_result = await _async_sync_calendar()

        return {
            "routine": enrich_routine(
                routine, dt_util.now().date()
            ),
            "calendar_sync": "success" if sync_result is not None else "failed",
        }

    async def delete_routine(call: ServiceCall):
        deleted = await storage.delete_routine(
            call.data["routine_id"]
        )

        if not deleted:
            raise HomeAssistantError(
                "Routine wurde nicht gefunden"
            )

        await notification_scheduler.async_reschedule()
        sync_result = await _async_sync_calendar()

        return {
            "success": True,
            "routine_id": call.data["routine_id"],
            "calendar_sync": "success" if sync_result is not None else "failed",
        }

    async def update_routine(call: ServiceCall):
        changes = {
            key: value
            for key, value in call.data.items()
            if key != "routine_id"
        }

        if "start_date" in changes:
            try:
                new_date = date.fromisoformat(
                    changes["start_date"]
                )
            except ValueError as err:
                raise HomeAssistantError(
                    "Ungültiges Datum"
                ) from err

            changes["next_due"] = new_date.isoformat()

        if "time" in changes:
            try:
                datetime.strptime(changes["time"], "%H:%M")
            except ValueError as err:
                raise HomeAssistantError(
                    "Ungültige Uhrzeit. Erwartet wird HH:MM."
                ) from err

        updated = await storage.update_routine(
            call.data["routine_id"],
            changes
        )

        if not updated:
            raise HomeAssistantError(
                "Routine wurde nicht gefunden"
            )

        routine = next(
            r for r in storage.get_routines()
            if r["id"] == call.data["routine_id"]
        )
        await notification_scheduler.async_reschedule()
        sync_result = await _async_sync_calendar()

        return {
            "routine": enrich_routine(
                routine, dt_util.now().date()
            ),
            "calendar_sync": "success" if sync_result is not None else "failed",
        }

    async def get_routines(call: ServiceCall):
        today = dt_util.now().date()

        routines = [
            enrich_routine(routine, today)
            for routine in storage.get_routines()
        ]

        return {"routines": routines}

    async def get_due_routines(call: ServiceCall):
        today = dt_util.now().date()

        routines = [
            enrich_routine(routine, today)
            for routine in storage.get_routines()
            if get_routine_status(routine, today)
            in ("overdue", "due_today")
        ]

        return {"routines": routines}

    async def get_upcoming_routines(call: ServiceCall):
        today = dt_util.now().date()
        end_date = today + timedelta(
            days=call.data["days"]
        )

        routines = []

        for routine in storage.get_routines():
            if not routine["active"]:
                continue

            next_due = date.fromisoformat(
                routine["next_due"]
            )

            if today < next_due <= end_date:
                routines.append(
                    enrich_routine(routine, today)
                )

        routines.sort(
            key=lambda routine: (
                routine["next_due"],
                routine.get("time", "09:00"),
            )
        )

        return {"routines": routines}

    async def get_schedule(call: ServiceCall):
        today = dt_util.now().date()
        end_date = today + timedelta(
            days=call.data["days"]
        )

        occurrences = []

        for routine in storage.get_routines():

            if not routine["active"]:
                continue

            interval = int(routine["interval_days"])

            if interval < 1:
                continue

            next_due = date.fromisoformat(
                routine["next_due"]
            )

            # An overdue routine has no projected future dates until it is
            # completed. Completion establishes a new schedule anchor.
            if next_due < today:
                continue

            while next_due <= end_date:

                occurrences.append({
                    "occurrence_id": (
                        f"{routine['id']}_{next_due.isoformat()}"
                    ),
                    "routine_id": routine["id"],
                    "name": routine["name"],
                    "category": routine["category"],
                    "date": next_due.isoformat(),
                    "time": routine.get("time", "09:00"),
                    "duration_minutes": routine.get(
                        "duration_minutes", 30
                    ),
                    "reminder_enabled": routine.get(
                        "reminder_enabled", True
                    ),
                    "reminder_minutes": routine.get(
                        "reminder_minutes", 30
                    ),
                    "interval_days": interval,
                })

                next_due += timedelta(days=interval)

        occurrences.sort(
            key=lambda item: (
                item["date"],
                item["time"],
                item["name"],
            )
        )

        return {
            "occurrences": occurrences,
            "count": len(occurrences),
            "start_date": today.isoformat(),
            "end_date": end_date.isoformat(),
        }

    async def complete_routine(call: ServiceCall):
        routine_id = call.data["routine_id"]

        routine = next(
            (
                r for r in storage.get_routines()
                if r["id"] == routine_id
            ),
            None,
        )

        if routine is None:
            raise HomeAssistantError(
                "Routine wurde nicht gefunden"
            )

        if not routine["active"]:
            raise HomeAssistantError(
                "Diese Routine ist deaktiviert"
            )

        today = dt_util.now().date()
        next_due = date.fromisoformat(routine["next_due"])

        if next_due > today and not call.data["force"]:
            raise HomeAssistantError(                "Diese Routine ist noch nicht fällig. "
                "Verwende force: true für eine vorzeitige Erledigung."
            )

        interval = int(routine["interval_days"])

        if interval < 1:
            raise HomeAssistantError(
                "Ungültiges Wiederholungsintervall"
            )

        completed_for = next_due

        # The next cycle always starts on the actual completion date.
        # This shifts the entire schedule for both early and late completion.
        next_due = today + timedelta(days=interval)

        changes = {
            "last_completed": today.isoformat(),
            "last_completed_for": completed_for.isoformat(),
            "next_due": next_due.isoformat(),
        }

        await storage.update_routine(
            routine_id,
            changes
        )

        updated_routine = next(
            r for r in storage.get_routines()
            if r["id"] == routine_id
        )
        await notification_scheduler.async_reschedule()
        sync_result = await _async_sync_calendar()

        return {
            "routine": enrich_routine(
                updated_routine, today
            ),
            "calendar_sync": "success" if sync_result is not None else "failed",
        }

    async def sync_calendar(call: ServiceCall):
        try:
            routines = [
                dict(routine)
                for routine in storage.get_routines()
            ]

            result = await hass.async_add_executor_job(
                sync_routines,
                entry.data,
                routines,
                call.data["days"],
                hass.config.time_zone,
            )

            return result

        except Exception as err:
            raise HomeAssistantError(
                f"CalDAV-Synchronisierung fehlgeschlagen: {err}"
            ) from err

    services = {
        "create_routine": (
            create_routine, CREATE_SCHEMA, SupportsResponse.ONLY
        ),
        "update_routine": (
            update_routine, UPDATE_SCHEMA, SupportsResponse.ONLY
        ),
        "delete_routine": (
            delete_routine, DELETE_SCHEMA, SupportsResponse.ONLY
        ),
        "get_routines": (
            get_routines, None, SupportsResponse.ONLY
        ),
        "get_due_routines": (
            get_due_routines, None, SupportsResponse.ONLY
        ),
        "get_upcoming_routines": (
            get_upcoming_routines,
            UPCOMING_SCHEMA,
            SupportsResponse.ONLY,
        ),
        "get_schedule": (
            get_schedule,
            SCHEDULE_SCHEMA,
            SupportsResponse.ONLY,
        ),
        "complete_routine": (
            complete_routine,
            COMPLETE_SCHEMA,
            SupportsResponse.ONLY,
        ),
        "sync_calendar": (
            sync_calendar,
            SYNC_SCHEMA,
            SupportsResponse.ONLY,
        ),
    }

    for name, (handler, schema, response) in services.items():
        hass.services.async_register(
            DOMAIN,
            name,
            handler,
            schema=schema,
            supports_response=response,
        )

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
):
    for name in (
        "create_routine",
        "update_routine",
        "delete_routine",
        "get_routines",
        "get_due_routines",
        "get_upcoming_routines",
        "get_schedule",
        "complete_routine",
        "sync_calendar",
    ):
        hass.services.async_remove(DOMAIN, name)

    notification_scheduler = hass.data[DOMAIN].pop(
        f"{entry.entry_id}_notifications", None
    )
    if notification_scheduler:
        await notification_scheduler.async_stop()

    unsubscribe_sync = hass.data[DOMAIN].pop(
        f"{entry.entry_id}_sync_unsub", None
    )
    if unsubscribe_sync:
        unsubscribe_sync()

    hass.data[DOMAIN].pop(entry.entry_id, None)

    if not any(
        other.state is ConfigEntryState.LOADED
        for other in hass.config_entries.async_entries(DOMAIN)
        if other.entry_id != entry.entry_id
    ):
        remove_extra_js_url(hass, CARD_URL)

    return True