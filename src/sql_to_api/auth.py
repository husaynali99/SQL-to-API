"""Constant-time HTTP Basic Auth and X-API-Key authentication."""

from __future__ import annotations

import base64
import secrets
from dataclasses import dataclass

from fastapi import HTTPException, Request, status


@dataclass(frozen=True)
class AuthConfig:
    """Authentication configuration for sql-to-api."""

    api_user: str | None = None
    api_pass: str | None = None
    api_key: str | None = None
    allow_anonymous: bool = False

    @property
    def basic_enabled(self) -> bool:
        """Return True if both Basic Auth username and password are configured."""
        return bool(self.api_user and self.api_pass)

    @property
    def api_key_enabled(self) -> bool:
        """Return True if a static API key is configured."""
        return bool(self.api_key)

    def validate_startup(self) -> None:
        """Enforce fail-closed startup unless auth is configured or anonymous is allowed.

        Raises:
            ValueError: If partial Basic Auth is configured or no auth is enabled
                without ``allow_anonymous=True``.
        """
        if bool(self.api_user) ^ bool(self.api_pass):
            raise ValueError(
                "Both SQL_API_USER and SQL_API_PASS must be set together for HTTP Basic Auth."
            )
        if not self.basic_enabled and not self.api_key_enabled and not self.allow_anonymous:
            raise ValueError(
                "Refusing to start without authentication. Set SQL_API_KEY or "
                "(SQL_API_USER + SQL_API_PASS), or pass --no-auth / SQL_API_ALLOW_ANONYMOUS=true."
            )


def _safe_compare(provided: str, expected: str) -> bool:
    """Compare two strings in constant time using secrets.compare_digest."""
    return secrets.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def verify_credentials(
    config: AuthConfig,
    api_key_header: str | None,
    authorization_header: str | None,
) -> bool:
    """Verify incoming request headers against the active AuthConfig.

    Args:
        config: Active authentication configuration.
        api_key_header: Value of the ``X-API-Key`` header, if present.
        authorization_header: Value of the ``Authorization`` header, if present.

    Returns:
        True if the request is authorized, False otherwise.
    """
    if config.allow_anonymous and not config.basic_enabled and not config.api_key_enabled:
        return True

    if (
        config.api_key_enabled
        and api_key_header is not None
        and config.api_key is not None
        and _safe_compare(api_key_header, config.api_key)
    ):
        return True

    if (
        config.basic_enabled
        and authorization_header is not None
        and authorization_header.lower().startswith("basic ")
        and config.api_user is not None
        and config.api_pass is not None
    ):
        encoded = authorization_header[6:].strip()
        try:
            decoded = base64.b64decode(encoded).decode("utf-8")
        except Exception:
            return False
        if ":" not in decoded:
            return False
        user, password = decoded.split(":", 1)
        user_ok = _safe_compare(user, config.api_user)
        pass_ok = _safe_compare(password, config.api_pass)
        if user_ok and pass_ok:
            return True

    return False


def build_auth_dependency(config: AuthConfig):  # type: ignore[no-untyped-def]
    """Create a FastAPI dependency callable enforcing ``config``."""

    def _dependency(request: Request) -> None:
        api_key_header = request.headers.get("X-API-Key")
        auth_header = request.headers.get("Authorization")
        if not verify_credentials(config, api_key_header, auth_header):
            headers = (
                {"WWW-Authenticate": 'Basic realm="sql-to-api"'} if config.basic_enabled else {}
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing authentication credentials",
                headers=headers,
            )

    return _dependency
