import logging

import voluptuous as vol

from caldav import DAVClient

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult

from .const import DOMAIN


_LOGGER = logging.getLogger(__name__)



def get_calendars(url, username, password, verify_ssl=True):
    """Connect to a CalDAV server and retrieve calendars."""

    client = DAVClient(
        url=url,
        username=username,
        password=password,
        timeout=15,
        ssl_verify_cert=True,
        auth_type="basic",
        ssl_verify_cert=verify_ssl,
    )

    try:
        principal = client.principal()
        calendars = principal.get_calendars()

        result = []

        for calendar in calendars:
            name = calendar.get_display_name()

            result.append({
                "name": name or "Unbenannter Kalender",
                "url": str(calendar.url),
            })

        return result

    finally:
        client.close()


class RoutineManagerConfigFlow(
    config_entries.ConfigFlow,
    domain=DOMAIN
):
    """Configuration flow for Routine Manager."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input=None
    ) -> FlowResult:

        if self._async_current_entries():
            return self.async_abort(
                reason="already_configured"
            )

        errors = {}

        if user_input is not None:

            try:
                calendars = await self.hass.async_add_executor_job(
                    get_calendars,
                    user_input["url"],
                    user_input["username"],
                    user_input["password"],
                    user_input.get("verify_ssl", True),
                )

                if not calendars:
                    errors["base"] = "no_calendars"

                else:
                    self._data = user_input
                    self._calendars = calendars

                    return await self.async_step_calendar()

            except Exception as err:
                _LOGGER.exception(
                    "CalDAV-Verbindung fehlgeschlagen: %s",
                    err
                )
                errors["base"] = "cannot_connect"

        schema = vol.Schema({
            vol.Required("url"): str,

            vol.Required("username"): str,

            vol.Required("password"): str,
            vol.Optional("verify_ssl", default=True): bool,
        })

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_calendar(
        self,
        user_input=None
    ) -> FlowResult:

        if user_input is not None:

            calendar = next(
                (
                    c for c in self._calendars
                    if c["url"] == user_input["calendar_url"]
                ),
                None,
            )

            if calendar is None:
                return self.async_abort(
                    reason="invalid_calendar"
                )

            return self.async_create_entry(
                title="Routine Manager",
                data={
                    **self._data,
                    "calendar_url": calendar["url"],
                    "calendar_name": calendar["name"],
                },
            )

        calendar_options = {
            calendar["url"]: calendar["name"]
            for calendar in self._calendars
        }

        schema = vol.Schema({
            vol.Required("calendar_url"): vol.In(
                calendar_options
            )
        })

        return self.async_show_form(
            step_id="calendar",
            data_schema=schema,
        )