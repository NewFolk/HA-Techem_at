"""Tests for Techem token extraction helpers."""

import pytest

from custom_components.techem.api import (
    extract_csrf_token,
    extract_login_action,
    extract_portal_auth_token,
    looks_like_login_page,
    resolve_login_url,
)
from custom_components.techem.exceptions import TechemApiError


def test_extract_portal_auth_token_from_html() -> None:
    html = '<a href="/home?p_auth=abc123XYZ">Login</a>'
    assert extract_portal_auth_token(html) == 'abc123XYZ'


def test_extract_portal_auth_token_from_liferay_escaped_html() -> None:
    html = r"<script>submitFormWithParams('p_auth\x3dxm0l8SgZ');</script>"
    assert extract_portal_auth_token(html) == "xm0l8SgZ"


def test_extract_csrf_token_from_meta_tag() -> None:
    html = '<meta name="csrf-token" content="csrf-token-1">'
    assert extract_csrf_token(html) == 'csrf-token-1'


def test_extract_csrf_token_from_script_fallback() -> None:
    html = '<script>Liferay.authToken = "csrf-token-2";</script>'
    assert extract_csrf_token(html) == 'csrf-token-2'


def test_extract_csrf_token_from_liferay_object() -> None:
    html = "<script>const config = {authToken: 'csrf-token-3'};</script>"
    assert extract_csrf_token(html) == "csrf-token-3"


def test_extract_modern_liferay_login_action() -> None:
    html = (
        "<script>form.action = '/en/home\\x3fp_p_id\\x3dLoginPortlet"
        "\\x26_login_jakarta.portlet.action\\x3d%2Flogin%2Flogin"
        "\\x26p_auth\\x3dportal-token';</script>"
    )
    assert extract_login_action(html) == (
        "/en/home?p_p_id=LoginPortlet"
        "&_login_jakarta.portlet.action=%2Flogin%2Flogin"
        "&p_auth=portal-token"
    )


def test_resolve_login_url_rejects_external_origin() -> None:
    with pytest.raises(TechemApiError, match="Unsafe Techem login action URL"):
        resolve_login_url("https://example.com/collect")


def test_resolve_login_url_accepts_portal_relative_action() -> None:
    assert resolve_login_url("/en/home?login=1") == (
        "https://kundenportal.techem.at/en/home?login=1"
    )


def test_detect_login_page() -> None:
    html = (
        "<form>"
        '<input name="_com_liferay_login_web_portlet_'
        'LoginPortlet_INSTANCE_irfelogin_login">'
        "</form>"
    )
    assert looks_like_login_page(html) is True
