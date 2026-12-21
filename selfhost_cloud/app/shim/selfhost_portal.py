"""Open the household's Link account page from Home Assistant, already signed in (optional).

The self-hosted server has a small account page (/portal/ under its base URL:
backups, password, sign out everywhere, what the server sees of this Home
Assistant). The Link account card's own "Manage account" button goes to the
Nabu Casa portal, so the screen adapter (selfhost-link-ui.js) hides it and
shows its own button that calls the websocket command registered here.

selfhost/portal_link (Home Assistant administrators only):
- {"check": true}: whether the button can be offered. Asks the server once
  (GET /instance/portal_link) and remembers a yes for CHECK_SECONDS, so older
  servers without the page keep the button hidden.
- otherwise: POST /instance/portal_link with Link's id token (the same login
  selfhost_recovery uses) returns a one-time URL, valid for 60 seconds, that
  signs the browser in to the account page. Nothing is stored or logged.
Both requests carry the X-Selfhost-Client capability header (selfhost_login).

selfhost/link_info (administrators only, shim 1.10.0, works signed out): the
address of the account page's "reset your password" view (<base>/portal/#forgot),
read from selfhost/cloud.json without any request. The signed-out Link screens
send "Forgot password?" there; with no answer the adapter hides that button.

Fail soft: every problem is a websocket error code; Link itself is never touched.
"""

from __future__ import annotations

import http.client
import json
import logging
import time
import urllib.error
import urllib.request

_LOGGER = logging.getLogger(__name__)

COMMAND = "selfhost/portal_link"
INFO_COMMAND = "selfhost/link_info"
RESET_PATH = "/portal/#forgot"
ENDPOINT = "/instance/portal_link"
TIMEOUT = 15
MAX_ANSWER = 4096
CHECK_SECONDS = 600
DATA_KEY = "selfhost_portal"


class PortalError(Exception):
    """One request failed; reason is a short stable code."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _call(settings, token: str, method: str) -> dict:
    from . import selfhost_login  # noqa: PLC0415

    # The capability header lets the server's 2-step settings know this Home Assistant can ask for a code.
    request = urllib.request.Request(settings.url + ENDPOINT, method=method, data=b"" if method == "POST" else None,
                                     headers={"Authorization": "Bearer " + token, "Accept": "application/json",
                                              selfhost_login.CLIENT_HEADER: selfhost_login.client_header()})
    try:
        # Never follows a redirect: the bearer token goes to the configured server only (a 30x is http_30x).
        with selfhost_login.open_no_redirect(request, context=settings.tls, timeout=TIMEOUT) as response:
            data = response.read(MAX_ANSWER + 1)
    except urllib.error.HTTPError as err:
        err.close()
        raise PortalError({401: "unauthorized", 403: "unauthorized", 404: "not_supported", 405: "not_supported",
                           429: "rate_limited", 501: "not_supported"}.get(err.code, f"http_{err.code}")) from None
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException):
        raise PortalError("unreachable") from None
    if len(data) > MAX_ANSWER:
        raise PortalError("invalid_answer")
    try:
        answer = json.loads(data)
    except ValueError:
        raise PortalError("invalid_answer") from None
    if not isinstance(answer, dict):
        raise PortalError("invalid_answer")
    return answer


def request_link(settings, token: str) -> str:
    """A one-time sign-in URL of this server's account page (executor)."""
    url = _call(settings, token, "POST").get("url")
    prefix = settings.url + "/portal/enter/"
    if not isinstance(url, str) or not url.startswith(prefix) or not url[len(prefix):].replace("-", "").replace(
            "_", "").isalnum() or len(url) > len(prefix) + 64:
        raise PortalError("invalid_answer")
    return url


def reset_url(settings) -> str | None:
    """The account page's password reset view on this server (https only)."""
    base = getattr(settings, "url", None)
    if not isinstance(base, str) or not base.startswith("https://") or any(c in base for c in "?#\\ "):
        return None
    return base.rstrip("/") + RESET_PATH


def available(settings, token: str) -> bool:
    """Whether the server has the account page (executor)."""
    try:
        return _call(settings, token, "GET").get("available") is True
    except PortalError as err:
        if err.reason == "not_supported":
            return False
        raise


async def async_setup(hass, get_cloud) -> list[str]:
    """Register the websocket command; returns warnings and never raises into Link."""
    if hass.data.get(DATA_KEY):
        return []
    try:
        import voluptuous as vol  # noqa: PLC0415

        from homeassistant.components import websocket_api  # noqa: PLC0415
    except Exception as err:  # noqa: BLE001 - only the account page button is affected
        _LOGGER.debug("Self-hosted Link account page button is off: %s", err)
        return ["portal_link_unavailable:import"]
    from . import selfhost_guard  # noqa: PLC0415

    config_dir = hass.config.config_dir
    known = {"at": None}

    async def _token(cloud) -> str:
        if cloud.is_logged_in is not True:
            raise PortalError("not_logged_in")
        try:
            await cloud.auth.async_check_token()
        except Exception:  # noqa: BLE001 - Link itself handles its login
            raise PortalError("token_unavailable") from None
        token = cloud.id_token
        if not isinstance(token, str) or not token:
            raise PortalError("token_unavailable")
        return token

    @websocket_api.require_admin
    @websocket_api.websocket_command({vol.Required("type"): COMMAND, vol.Optional("check"): bool})
    @websocket_api.async_response
    async def handle(hass, connection, msg) -> None:
        try:
            if msg.get("check") and known["at"] is not None and time.monotonic() - known["at"] < CHECK_SECONDS:
                connection.send_result(msg["id"], {"available": True})
                return
            token = await _token(get_cloud())
            try:
                settings = await hass.async_add_executor_job(selfhost_guard.load_settings, config_dir)
            except Exception:  # noqa: BLE001
                raise PortalError("settings_unavailable") from None
            if msg.get("check"):
                result = await hass.async_add_executor_job(available, settings, token)
                known["at"] = time.monotonic() if result else None
                connection.send_result(msg["id"], {"available": result})
                return
            url = await hass.async_add_executor_job(request_link, settings, token)
            known["at"] = time.monotonic()
            connection.send_result(msg["id"], {"url": url})
        except PortalError as err:
            connection.send_error(msg["id"], err.reason, "The Link account page is not available right now")
        except Exception as err:  # noqa: BLE001 - never disturb Link
            _LOGGER.debug("Account page link failed: %s", err)
            connection.send_error(msg["id"], "unavailable", "The Link account page is not available right now")

    @websocket_api.require_admin
    @websocket_api.websocket_command({vol.Required("type"): INFO_COMMAND})
    @websocket_api.async_response
    async def info(hass, connection, msg) -> None:
        try:
            settings = await hass.async_add_executor_job(selfhost_guard.load_settings, config_dir)
            url = reset_url(settings)
        except Exception as err:  # noqa: BLE001 - the button is hidden instead
            _LOGGER.debug("Link info unavailable: %s", err)
            url = None
        connection.send_result(msg["id"], {"reset_url": url} if url else {})

    warnings = []
    try:
        websocket_api.async_register_command(hass, handle)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Self-hosted Link account page button is off: %s", err)
        return ["portal_link_unavailable:" + type(err).__name__]
    try:
        websocket_api.async_register_command(hass, info)
    except Exception as err:  # noqa: BLE001 - only "Forgot password?" is hidden
        _LOGGER.debug("Self-hosted Link info command is off: %s", err)
        warnings.append("link_info_unavailable:" + type(err).__name__)
    hass.data[DATA_KEY] = True
    return warnings
