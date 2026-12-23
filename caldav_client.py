"""Shared CalDAV client setup for configuration and synchronization."""

from contextlib import contextmanager
import os
import ssl
import tempfile

from caldav import DAVClient


@contextmanager
def caldav_client(connection, timeout=30):
    """Create a CalDAV client and safely manage an optional custom CA bundle."""

    verify_ssl = connection.get("verify_ssl", True)
    ca_cert = (connection.get("ca_cert") or "").strip()
    ca_path = None
    client = None

    try:
        if verify_ssl and ca_cert:
            # Validate the PEM before writing it and passing it to the HTTP client.
            ssl.create_default_context(cadata=ca_cert)
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", suffix=".pem", delete=False
            ) as certificate_file:
                certificate_file.write(ca_cert)
                ca_path = certificate_file.name

        client = DAVClient(
            url=connection.get("url") or "",
            username=connection.get("username") or None,
            password=connection.get("password") or None,
            timeout=timeout,
            auth_type=(
                None if connection.get("auth_type", "auto") == "auto"
                else connection.get("auth_type")
            ),
            ssl_verify_cert=ca_path or verify_ssl,
            enable_rfc6764=True,
        )
        yield client
    finally:
        try:
            if client is not None:
                client.close()
        finally:
            if ca_path:
                try:
                    os.unlink(ca_path)
                except FileNotFoundError:
                    pass
