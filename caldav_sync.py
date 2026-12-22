from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from caldav import DAVClient
from icalendar import Alarm, Calendar, Event


def _build_event(
    routine,
    due_date,
    uid,
    timezone_info,
):
    """Build a timed calendar event with an optional display alarm."""

    start_time = time.fromisoformat(
        routine.get("time", "09:00")
    )
    start = datetime.combine(
        due_date,
        start_time,
        tzinfo=timezone_info,
    )
    end = start + timedelta(
        minutes=int(routine.get("duration_minutes", 30))
    )

    calendar_data = Calendar()
    calendar_data.add("prodid", "-//Routine Manager//Home Assistant//DE")
    calendar_data.add("version", "2.0")

    event = Event()
    event.add("uid", uid)
    event.add("dtstamp", datetime.now(timezone.utc))
    event.add("summary", routine["name"])
    event.add(
        "description",
        (
            f"Routine: {routine['name']}\n"
            f"Kategorie: {routine.get('category', 'Sonstiges')}"
        ),
    )
    event.add("dtstart", start)
    event.add("dtend", end)

    if routine.get("reminder_enabled", True):
        reminder_minutes = int(
            routine.get("reminder_minutes", 30)
        )

        alarm = Alarm()
        alarm.add("action", "DISPLAY")
        alarm.add(
            "description",
            f"Erinnerung: {routine['name']}",
        )
        alarm.add(
            "trigger",
            timedelta(minutes=-reminder_minutes),
        )
        event.add_component(alarm)

    calendar_data.add_component(event)
    return calendar_data


def sync_routines(
    connection,
    routines,
    days=90,
    timezone_name="UTC",
):
    """Create or update timed routine events on the configured CalDAV server."""

    client = DAVClient(
        url=connection["url"],
        username=connection["username"],
        password=connection["password"],
        timeout=30,
        ssl_verify_cert=connection.get("verify_ssl", True),
        auth_type="basic",
    )

    created = 0
    updated = 0

    try:
        calendar = client.calendar(
            url=connection["calendar_url"]
        )

        timezone_info = ZoneInfo(timezone_name)
        today = datetime.now(timezone_info).date()
        end_date = today + timedelta(days=days)

        # Only events owned by Routine Manager are modified.
        existing_events = {}
        expected_uids = set()

        for event in calendar.get_events():
            component = event.get_icalendar_component()
            uid = str(component.get("uid", ""))

            if uid.startswith("routine-"):
                existing_events[uid] = event

        for routine in routines:
            if not routine.get("active", True):
                continue

            interval = int(routine["interval_days"])
            if interval < 1:
                continue

            due_date = date.fromisoformat(routine["next_due"])

            # Do not project future events from an overdue date.
            # The next event is scheduled only after actual completion.
            if due_date < today:
                continue

            while due_date <= end_date:
                uid = (
                    f"routine-{routine['id']}-"
                    f"{due_date.isoformat()}@routine-manager.local"
                )
                expected_uids.add(uid)
                calendar_data = _build_event(
                    routine,
                    due_date,
                    uid,
                    timezone_info,
                )

                if uid in existing_events:
                    event = existing_events[uid]
                    new_component = next(
                        item for item in calendar_data.subcomponents
                        if item.name == "VEVENT"
                    )

                    with event.edit_icalendar_component() as component:
                        component["summary"] = new_component["summary"]
                        component["description"] = new_component["description"]
                        component["dtstart"] = new_component["dtstart"]
                        component["dtend"] = new_component["dtend"]

                        # Replace any previous Routine Manager alarm.
                        component.subcomponents = [
                            item for item in component.subcomponents
                            if item.name != "VALARM"
                        ]

                        for alarm in new_component.subcomponents:
                            component.add_component(alarm)

                    event.save()
                    updated += 1
                else:
                    calendar.add_event(ical=calendar_data)
                    created += 1

                due_date += timedelta(days=interval)

        # Remove stale Routine Manager events (deleted routines, disabled
        # routines, or occurrences no longer inside the configured horizon).
        deleted = 0
        for uid, event in existing_events.items():
            if uid not in expected_uids:
                event.delete()
                deleted += 1

        return {
            "created": created,
            "updated": updated,
            "deleted": deleted,
            "total": created + updated,
        }

    finally:
        client.close()
