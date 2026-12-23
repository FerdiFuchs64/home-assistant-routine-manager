"""Native Home Assistant notifications for due routines."""

from datetime import datetime, time, timedelta
import logging

from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.util import dt as dt_util

_LOGGER = logging.getLogger(__name__)


class RoutineNotificationScheduler:
    """Schedule due and optional advance notifications via notify.notify."""

    def __init__(self, hass, storage):
        self.hass = hass
        self.storage = storage
        self._unsubscribers = []

    async def async_start(self):
        """Restore all pending notifications after Home Assistant starts."""
        await self.async_reschedule()

    async def async_stop(self):
        """Cancel all scheduled callbacks."""
        self._cancel_pending()

    def _cancel_pending(self):
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()

    async def async_reschedule(self):
        """Rebuild the notification schedule from the current routine data."""
        self._cancel_pending()
        now = dt_util.now()
        timezone = dt_util.get_time_zone(self.hass.config.time_zone)

        for routine in self.storage.get_routines():
            if not routine.get("active", True):
                continue
            try:
                due_date = datetime.strptime(routine["next_due"], "%Y-%m-%d").date()
                due_time = time.fromisoformat(routine.get("time", "09:00"))
            except (KeyError, TypeError, ValueError):
                _LOGGER.warning("Routine notification skipped: invalid date/time for %s", routine.get("name", routine.get("id")))
                continue

            due_at = datetime.combine(due_date, due_time, tzinfo=timezone)
            token = f"{due_date.isoformat()}@{due_time.strftime('%H:%M')}"
            if routine.get("_due_notification_sent") != token:
                self._schedule(routine["id"], token, "due", due_at)

            if routine.get("reminder_enabled", True) and routine.get("_reminder_notification_sent") != token:
                minutes = int(routine.get("reminder_minutes", 30))
                if minutes > 0:
                    reminder_at = due_at - timedelta(minutes=minutes)
                    if reminder_at > now:
                        self._schedule(routine["id"], token, "reminder", reminder_at)

    def _schedule(self, routine_id, token, kind, when):
        async def _fire(_now):
            routine = next((item for item in self.storage.get_routines() if item.get("id") == routine_id), None)
            if routine is None or not routine.get("active", True):
                return
            current_token = f"{routine.get('next_due')}@{routine.get('time', '09:00')}"
            marker = "_due_notification_sent" if kind == "due" else "_reminder_notification_sent"
            if current_token != token or routine.get(marker) == token:
                return
            name = routine.get("name", "Routine")
            scheduled_time = time.fromisoformat(routine.get("time", "09:00")).strftime("%H:%M")
            if kind == "reminder":
                minutes = int(routine.get("reminder_minutes", 30))
                message = f"{name} ist um {scheduled_time} fällig (in {minutes} Minuten)."
            else:
                message = f"{name} ist um {scheduled_time} fällig."
            try:
                await self.hass.services.async_call("notify", "notify", {"title": name, "message": message}, blocking=True)
            except Exception:
                _LOGGER.exception("Home Assistant notification failed for routine %s", name)
                return
            await self.storage.update_routine(routine_id, {marker: token})

        self._unsubscribers.append(async_track_point_in_time(self.hass, _fire, when))
