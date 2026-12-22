# Security Policy

## Supported versions

Security fixes are applied to the latest version on the default branch. Please update to the latest version before reporting an issue.

## Reporting a vulnerability

Please do not publish passwords, access tokens, private URLs, or exploit details in public issues.

Use GitHub's private vulnerability reporting for this repository:
https://github.com/FerdiFuchs64/home-assistant-routine-manager/security/advisories/new

If private reporting is unavailable, open a public issue asking for a private contact method without including sensitive details.

## Credential handling

- Use a dedicated Nextcloud app password with the minimum required access.
- Do not commit credentials, private server addresses, Home Assistant backups, `.storage` files, or logs containing personal information.
- Revoke and replace any credential that may have been exposed.
- TLS certificate verification is enabled for CalDAV connections. Keep it enabled and use a certificate trusted by Home Assistant.
