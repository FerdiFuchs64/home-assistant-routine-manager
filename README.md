# Routine Manager

[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-Custom%20Integration-18BCF2?logo=homeassistant)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[![Add repository to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=FerdiFuchs64&repository=home-assistant-routine-manager&category=integration)

A custom integration for [Home Assistant](https://www.home-assistant.io/) to manage recurring household routines and optionally synchronize their scheduled occurrences with compatible CalDAV calendar servers. The repository also includes a Lovelace dashboard card.

## Features

- Create, edit, complete, and delete recurring routines.
- Set a recurrence interval in days and track the next due date.
- See whether a routine is upcoming, due today, overdue, or inactive.
- Complete a routine early with confirmation.
- Configure a start time, duration, and optional advance reminder.
- Send native Home Assistant app notifications when a routine becomes due and, optionally, a configurable number of minutes beforehand. Notifications use Home Assistant's global `notify.notify` service.
- Choose a Material Design Icon for each routine.
- Optionally show a routine's calculated end time on the dashboard card.
- Retrieve due routines, upcoming routines, and a projected schedule through Home Assistant actions.
- Synchronize routine events with a selected CalDAV calendar.
- Automatically synchronize after routine changes and once daily at 03:00 (Home Assistant local time).
- Store routine data in Home Assistant's built-in storage.

## Why CalDAV instead of a native Home Assistant calendar?

Routine Manager deliberately writes routine appointments to an external CalDAV calendar instead of maintaining a separate calendar entity inside Home Assistant. Home Assistant's calendar interface is primarily an integration-facing interface: calendar providers expose events to dashboards and automations, while event creation, editing, and deletion depend on the capabilities implemented by each provider. A custom calendar maintained only inside this integration would be a second, isolated event store and would not automatically be available in Nextcloud or other calendar apps.

CalDAV provides one standards-based source of truth. Routine Manager can create, update, and remove only its own events on the selected calendar, while the same appointments remain accessible in Nextcloud and on synchronized phones and computers. Home Assistant can independently connect to that same CalDAV account and display the calendar as a native `calendar.*` entity. This avoids duplicate calendar data and keeps calendar management interoperable across platforms.

## Show the Nextcloud calendar in Home Assistant

Routine Manager writes events to the CalDAV calendar selected during its setup. To display those events in Home Assistant's built-in Calendar dashboard as well, add the same Nextcloud account using Home Assistant's built-in **CalDAV** integration:

1. In Nextcloud, open **Calendar settings** and copy the CalDAV address, or use the server DAV endpoint below.
2. In Home Assistant, open **Settings → Devices & services → Add integration**.
3. Search for **CalDAV** and select the built-in integration.
4. Enter your Nextcloud server URL, username, and password. The usual server endpoint is:

   ```text
   https://your-nextcloud.example.com/remote.php/dav
   ```

5. If your Nextcloud account uses two-factor authentication, create a dedicated app password in Nextcloud under **Personal settings → Security → Devices & sessions** and use that password in Home Assistant.
6. Finish setup and open the **Calendar** dashboard. The calendars discovered from your Nextcloud account should be available there as calendar entities.

The built-in Home Assistant CalDAV integration is read-oriented for calendar display and automation use; Routine Manager remains responsible for writing its routine events. The built-in integration refreshes calendar data approximately every 15 minutes, so newly synchronized routine events may not appear immediately. See the [official Home Assistant CalDAV documentation](https://www.home-assistant.io/integrations/caldav/) for current setup details and troubleshooting.

If your Nextcloud server uses a private or self-signed certificate, Home Assistant's CalDAV integration may require certificate verification to be disabled in its reconfiguration options. Prefer installing/trusting the correct CA certificate where possible instead of disabling verification.

## Requirements

- Home Assistant 2026.3 or newer (for local integration branding).
- A supported Home Assistant installation with custom integrations enabled.
- A CalDAV-compatible calendar server with at least one calendar.
- Home Assistant must be able to reach the provider's CalDAV endpoint.
- Authentication credentials supported by the provider (for example, an app password or bearer token).

## Installation

### Install with HACS

[![Add repository to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=FerdiFuchs64&repository=home-assistant-routine-manager&category=integration)

1. Open the link above and confirm adding this repository to HACS.
2. In Home Assistant, open **HACS** and download **Routine Manager**.
3. Restart Home Assistant.
4. Open **Settings → Devices & services → Add integration** and search for **Routine Manager**.

This repository is currently installed as a custom HACS repository. It is not yet part of the default HACS catalog.

### Manual installation

Create the integration directory and copy the repository files into it:

```bash
mkdir -p /config/custom_components/routine_manager
```

Copy these files and folders from the repository into `/config/custom_components/routine_manager/`:

- `__init__.py`
- `caldav_client.py`
- `caldav_sync.py`
- `config_flow.py`
- `const.py`
- `manifest.json`
- `notifications.py`
- `storage.py`
- `translations/`

Alternatively, clone this repository directly into the integration directory if it is empty:

```bash
git clone https://github.com/FerdiFuchs64/home-assistant-routine-manager.git /config/custom_components/routine_manager
```

Restart Home Assistant.

### 2. Configure your CalDAV provider

1. Open **Settings → Devices & services → Add integration**.
2. Search for **Routine Manager**.
3. Enter a full CalDAV URL, a server domain, or an email address for automatic CalDAV discovery.
4. Choose automatic authentication or explicitly select Basic, Digest, or Bearer authentication.
5. Enter the required credentials and optionally provide a custom CA certificate in PEM format.
6. Select the calendar that should receive routine events.

A CalDAV URL is provider-specific. For example, a Nextcloud server commonly uses:

```text
https://your-server.example.com/remote.php/dav/
```

If your provider supports RFC 6764 service discovery, you can often enter its domain or email address instead of the full CalDAV endpoint. Discovery depends on the provider publishing the required DNS records.

**Provider compatibility:** Routine Manager is designed for CalDAV rather than for one specific provider. It uses the CalDAV library's server discovery and compatibility handling and supports automatic authentication negotiation as well as Basic, Digest, and Bearer authentication. It can therefore work with many standards-compatible servers, including Nextcloud, iCloud, Radicale, Baïkal, and other CalDAV implementations, provided their authentication method is supported. Provider-specific OAuth2-only flows, interactive browser sign-in, and token renewal are not implemented universally and may require a dedicated integration.

**TLS certificates:** Certificate verification is enabled by default. Servers using a private certificate authority can be configured by pasting the CA certificate or CA bundle in PEM format. The certificate is written to a temporary file only while a connection is active and is removed afterwards. Disabling certificate verification is available as a fallback for trusted test or local environments, but weakens connection security and should not be used for internet-facing servers.

## 3. Add the Lovelace card

The JavaScript card is bundled with the integration. When Routine Manager is set up, Home Assistant serves and loads it automatically on frontend pages. It is intentionally registered as an integration frontend module rather than as a separate entry in **Settings → Dashboards → Resources**. No manual copy to `/config/www` and no manual resource entry are required.

To add it to a dashboard:

1. Open your dashboard and choose **Edit dashboard**.
2. Select **Add card**.
3. Find **Routine Manager** under the custom cards. The picker shows a live preview of the actual card.
4. Select it to add a working card, then save. The visual card editor lets you change the title and display options.

Example YAML for the manual editor:

```yaml
type: custom:routine-manager-card
title: My Routines
```

The card uses Home Assistant frontend components for its dialog, form selectors, icon picker, and buttons. Its routine list is a custom layout.

### Updating

Update Routine Manager through HACS (or pull the latest repository files if installed manually), then restart Home Assistant. The card JavaScript is served from the integration itself, so its URL does not need to be changed after updates.

## Card options

| Option | Type | Default | Description |
|---|---|---|---|
| `type` | string | required | `custom:routine-manager-card` |
| `title` | string | `Routinen` | Card heading |
| `show_inactive` | boolean | `false` | Include inactive routines |
| `show_end_time` | boolean | `false` | Show each routine's end time |

## Available Home Assistant actions

All actions are registered under the `routine_manager` domain.

### Create a routine

```yaml
action: routine_manager.create_routine
data:
  name: Vacuuming
  category: Household
  interval_days: 7
  start_date: "2026-12-28"
  time: "09:00"
  duration_minutes: 30
  reminder_enabled: true
  reminder_minutes: 30
```

Required fields: `name`, `interval_days`, and `start_date`.

Optional fields include `category`, `time`, `duration_minutes`, `reminder_enabled`, `reminder_minutes`, `icon`, and `show_end_time`. The reminder fields also control native Home Assistant advance notifications; the due notification is always sent.

### Get all routines

```yaml
action: routine_manager.get_routines
response_variable: routine_data
```

### Get due routines

```yaml
action: routine_manager.get_due_routines
response_variable: routine_data
```

### Get upcoming routines

```yaml
action: routine_manager.get_upcoming_routines
data:
  days: 30
response_variable: routine_data
```

### Get the projected schedule

```yaml
action: routine_manager.get_schedule
data:
  days: 90
response_variable: schedule
```

### Complete a routine

```yaml
action: routine_manager.complete_routine
data:
  routine_id: "YOUR_ROUTINE_ID"
response_variable: result
```

Set `force: true` to allow early completion. The next interval starts on the actual completion date.

### Update a routine

```yaml
action: routine_manager.update_routine
data:
  routine_id: "YOUR_ROUTINE_ID"
  time: "10:00"
  duration_minutes: 45
```

Only supplied fields are changed. Updating `start_date` also resets `next_due` to that date.

### Delete a routine

```yaml
action: routine_manager.delete_routine
data:
  routine_id: "YOUR_ROUTINE_ID"
```

### Synchronize the calendar manually

```yaml
action: routine_manager.sync_calendar
data:
  days: 90
response_variable: sync_result
```

## Calendar synchronization

- Routine events are generated for the next 90 days by default.
- Each event uses the routine's configured start time and duration.
- Optional display alarms are included in iCalendar events. Independently, native Home Assistant notifications are sent through `notify.notify`: one when the routine is due and an optional advance reminder.
- The Home Assistant configured time zone is used.
- Changes are synchronized after routine creation, editing, completion, and deletion.
- A daily synchronization runs at 03:00 Home Assistant local time.
- If synchronization fails, the routine remains stored in Home Assistant; the error is logged and a later synchronization can retry.
- Only calendar events with the Routine Manager UID prefix are modified or removed. Unrelated calendar events are left untouched.

## Data and privacy

- Routine data is stored locally in Home Assistant's `.storage` directory.
- CalDAV credentials and custom CA certificate text are stored in the Home Assistant config entry.
- Custom CA certificate files are temporary and removed after each connection.
- Use a dedicated app password and revoke it if you suspect it has been exposed.
- Do not publish Home Assistant backups, `.storage` files, logs, database exports, or screenshots containing personal information.

## Repository structure

```text
.
├── __init__.py
├── caldav_client.py
├── caldav_sync.py
├── config_flow.py
├── const.py
├── manifest.json
├── notifications.py
├── storage.py
├── translations/
│   └── de.json
├── www/
│   └── routine-manager-card-v15.js
├── LICENSE
└── SECURITY.md
```

## Troubleshooting

**The integration does not appear**

- Confirm that the files are in `/config/custom_components/routine_manager/`.
- Check that `manifest.json` is valid JSON.
- Restart Home Assistant and inspect its logs.

**CalDAV connection fails**

- Verify the server URL, domain, or email address and the credentials.
- Check whether the provider requires an app password or bearer token.
- Confirm that Home Assistant can reach the CalDAV server.
- For private certificate authorities, provide the CA certificate in PEM format.
- Check the Home Assistant log for the underlying connection error.

**The dashboard card is not found**

- Confirm that the JavaScript file is in `/config/www/`.
- Confirm that the resource URL starts with `/local/` and uses the JavaScript module type.
- Reload the browser or Home Assistant app after changing the resource.

**A calendar event does not update**

- Run `routine_manager.sync_calendar` manually.
- Inspect the action response and Home Assistant logs.

## Contributing

Bug reports and pull requests are welcome. When reporting an issue, include the Home Assistant version, the integration version, sanitized logs, and clear reproduction steps. Remove usernames, server URLs, IP addresses, tokens, and passwords from logs before posting.

## Security

Please do not report security vulnerabilities in public issues. See [SECURITY.md](SECURITY.md) for responsible disclosure instructions.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
