import logging

from homeassistant import config_entries

import voluptuous as vol

from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .caldav_client import caldav_client
from .const import DOMAIN


_LOGGER = logging.getLogger(__name__)


def get_calendars(connection):
    """Connect to a CalDAV server and retrieve calendars."""

    result = []
    with caldav_client(connection, timeout=15) as client:
        principal = client.principal()
        calendars = principal.get_calendars()

        for calendar in calendars:
            name = calendar.get_display_name()
            result.append({
                "name": name or "Unbenannter Kalender",
                "url": str(calendar.url),
            })

    return result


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
            if (
                user_input.get("auth_type") in ("basic", "digest")
                and not user_input.get("username", "").strip()
            ):
                errors["base"] = "missing_username"
            else:
                try:
                    calendars = await self.hass.async_add_executor_job(
                        get_calendars,
                        user_input,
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
            vol.Optional("url", default=""): selector.TextSelector(
                selector.TextSelectorConfig(
                    type=selector.TextSelectorType.URL,
                    autocomplete="url",
                )
            ),
            vol.Optional("username", default=""): str,
            vol.Required("password"): str,
            vol.Optional(
                "auth_type",
                default="auto",
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {"value": "auto", "label": "Automatisch erkennen"},
                        {"value": "basic", "label": "Basic"},
                        {"value": "digest", "label": "Digest"},
                        {"value": "bearer", "label": "Bearer-Token"},
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional("verify_ssl", default=True): bool,
            vol.Optional("ca_cert", default=""): selector.TextSelector(
                selector.TextSelectorConfig(multiline=True)
            ),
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
