# Routine Manager

[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-Custom%20Integration-18BCF2?logo=homeassistant)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[![Add repository to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=FerdiFuchs64&repository=home-assistant-routine-manager&category=integration)

A custom integration for [Home Assistant](https://www.home-assistant.io/) to manage recurring household routines and optionally synchronize their scheduled occurrences with any compatible CalDAV calendar server. The repository also includes a Lovelace dashboard card.

## Features

- Create, edit, complete, and delete recurring routines.
- Set a recurrence interval in days and track the next due date.
- See whether a routine is upcoming, due today, overdue, or inactive.
- Complete a routine early with confirmation.
- Configure a start time, duration, and optional calendar reminder.
- Choose a Material Design Icon for each routine.
- Optionally show a routine's calculated end time on the dashboard card.
- Retrieve due routines, upcoming routines, and a projected schedule through Home Assistant actions.
- Synchronize routine events with a selected CalDAV calendar.
- Automatically synchronize after routine changes and once daily at 03:00 (Home Assistant local time).
- Store routine data in Home Assistant's built-in storage.

## Requirements

- Home Assistant 2026.3 or newer (for local integration branding).
- A supported Home Assistant installation with custom integrations enabled.
- A CalDAV-compatible calendar server with at least one calendar.
- An app-specific password is recommended when supported by your provider.
- Home Assistant must be able to reach your provider's CalDAV endpoint.
- The CalDAV server must present a TLS certificate trusted by the Home Assistant host.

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
- `caldav_sync.py`
- `config_flow.py`
- `const.py`
- `manifest.json`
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
3. Enter your provider's CalDAV URL, username, and password or app-specific password.
4. Select the calendar that should receive routine events.

A CalDAV URL is provider-specific. For example, a Nextcloud server commonly uses:

```text
https://your-server.example.com/remote.php/dav/
```

Use your own server address. Do not put credentials or private server details into the repository.

**Provider compatibility:** The integration currently uses CalDAV with HTTP Basic authentication. It works with providers that expose a compatible CalDAV endpoint and accept a username/password or app-specific password. Providers that require an OAuth-only login flow are not supported by this version. Nextcloud is one possible provider, not a requirement.

**TLS certificate verification is enabled.** Use a valid certificate whose issuing CA is trusted by Home Assistant. Self-signed or otherwise untrusted certificates will cause the connection to fail; do not disable certificate verification on an internet-facing connection.

### 3. Add the Lovelace card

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

Optional fields include `category`, `time`, `duration_minutes`, `reminder_enabled`, `reminder_minutes`, `icon`, and `show_end_time`.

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
- Optional display alarms are included in iCalendar events.
- The Home Assistant configured time zone is used.
- Changes are synchronized after routine creation, editing, completion, and deletion.
- A daily synchronization runs at 03:00 Home Assistant local time.
- If synchronization fails, the routine remains stored in Home Assistant; the error is logged and a later synchronization can retry.
- Only calendar events with the Routine Manager UID prefix are modified or removed. Unrelated calendar events are left untouched.

## Data and privacy

- Routine data is stored locally in Home Assistant's `.storage` directory.
- CalDAV credentials are entered through Home Assistant's config flow and are not hard-coded in this repository.
- Use a dedicated app password and revoke it if you suspect it has been exposed.
- Do not publish Home Assistant backups, `.storage` files, logs, database exports, or screenshots containing personal information.

## Repository structure

```text
.
├── __init__.py
├── caldav_sync.py
├── config_flow.py
├── const.py
├── manifest.json
├── storage.py
├── translations/
│   └── de.json
├── www/
│   └── routine-manager-card-v15.js
├── LICENSE
└── README.md
```

## Troubleshooting

**The integration does not appear**

- Confirm that the files are in `/config/custom_components/routine_manager/`.
- Check that `manifest.json` is valid JSON.
- Restart Home Assistant and inspect its logs.

**CalDAV connection fails**

- Verify the CalDAV URL, username, and password or app-specific password.
- Confirm that Home Assistant can reach the CalDAV server.
- Check that the server uses a valid TLS certificate trusted by Home Assistant.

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
