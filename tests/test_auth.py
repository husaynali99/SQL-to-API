"""Tests for constant-time HTTP Basic Auth, X-API-Key, and fail-closed startup."""

from __future__ import annotations

import base64

import pytest

from sql_to_api.auth import AuthConfig, verify_credentials


def test_fail_closed_without_credentials() -> None:
    cfg = AuthConfig()
    with pytest.raises(ValueError, match="Refusing to start"):
        cfg.validate_startup()


def test_allow_anonymous_override() -> None:
    cfg = AuthConfig(allow_anonymous=True)
    cfg.validate_startup()
    assert verify_credentials(cfg, None, None) is True


def test_basic_auth_valid_and_invalid() -> None:
    cfg = AuthConfig(api_user="analyst", api_pass="s3cr3t")
    cfg.validate_startup()

    valid_token = base64.b64encode(b"analyst:s3cr3t").decode("ascii")
    wrong_token = base64.b64encode(b"analyst:wrong").decode("ascii")

    assert verify_credentials(cfg, None, f"Basic {valid_token}") is True
    assert verify_credentials(cfg, None, f"Basic {wrong_token}") is False
    assert verify_credentials(cfg, None, None) is False


def test_api_key_auth_valid_and_invalid() -> None:
    cfg = AuthConfig(api_key="super-secret-key")
    cfg.validate_startup()

    assert verify_credentials(cfg, "super-secret-key", None) is True
    assert verify_credentials(cfg, "wrong-key", None) is False
    assert verify_credentials(cfg, None, None) is False
