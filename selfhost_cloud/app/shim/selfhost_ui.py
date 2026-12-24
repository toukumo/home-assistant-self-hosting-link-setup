"""Self-hosted Link wording in Home Assistant's own Link notices and screens.

Both parts are optional and run after Link has started; neither can stop it.
Each returns warnings for the shim status instead of raising.

- Notices: hass-nabucasa's remote access notifications say "Home Assistant
  Cloud" and send the owner to the Nabu Casa account portal, which has nothing
  to do with a self-hosted server. Their texts (hass_nabucasa.const) are
  replaced (one language: the one Home Assistant is set to), and Core's notification hook (CloudClient.user_message) rewrites
  the title and any message that still links to the portal.
- Frontend: selfhost-link-ui.js, next to this file, adjusts the Link screens
  (see that file). It is served from a static path whose name carries the
  file's hash, and loaded with frontend.add_extra_js_url. Home Assistant
  serves static paths and extra modules without a login, so that file holds
  UI text only.

Names follow the running Core, as its own screens do (shim 1.12.0): "Cloud"
before 2026.12, "Link" from it. Texts carry {product} ("Self-hosted Cloud" /
"Self-hosted Link") and {short} ("Cloud" / "Link") and are filled once at
import (a Core change always restarts). The app's own name stays literal.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
import re

_LOGGER = logging.getLogger(__name__)

CORE_VERSION = re.compile(r"(\d{4})\.(\d{1,2})(?!\d)")
PLACEHOLDER = re.compile(r"\{([a-z]+)\}")


def era(version: str | None = None) -> str:
    """The name era: "cloud" for a Core before 2026.12, otherwise (also unknown) "link".

    version: a Core version string (betas and dev builds too); None reads the running Core.
    """
    month = core_month(version)
    return "cloud" if month is not None and month < (2026, 12) else "link"


def core_month(version: str | None = None) -> tuple[int, int] | None:
    """(year, month) of a Core version, or None when it cannot be read."""
    if version is None:
        try:
            from homeassistant.const import MAJOR_VERSION, MINOR_VERSION  # noqa: PLC0415

            version = f"{MAJOR_VERSION}.{MINOR_VERSION}"
        except Exception:  # noqa: BLE001 - unknown Core: today's name
            return None
    match = CORE_VERSION.match(str(version).strip())
    return (int(match[1]), int(match[2])) if match else None


def names(version: str | None = None) -> dict[str, str]:
    short = "Cloud" if era(version) == "cloud" else "Link"
    return {"short": short, "product": "Self-hosted " + short}


def fill(text: str, words: dict[str, str] | None = None, **extra: str) -> str:
    """text with {short}/{product} (and any extra {name}) filled; other braces stay."""
    values = {**(words if words is not None else NAMES), **extra}
    return PLACEHOLDER.sub(lambda match: values.get(match[1], match[0]), text)


LANGUAGES = ("en", "ko", "ja")


def language(hass) -> str:
    """The language Home Assistant is set to: en, ko or ja (English for any other or unknown)."""
    code = getattr(getattr(hass, "config", None), "language", None)
    base = code.lower().replace("_", "-").split("-")[0] if isinstance(code, str) else ""
    return base if base in LANGUAGES else "en"


def one(text: str, lang: str, separator: str = "\n\n") -> str:
    """One language of a text written as its English, Korean and Japanese parts, in that order."""
    parts = text.split(separator)
    return parts[LANGUAGES.index(lang)] if len(parts) == len(LANGUAGES) else text


NAMES = names()
TITLE = NAMES["product"]
SCRIPT = "selfhost-link-ui.js"
URL_PREFIX = "/selfhost_link/ui-"
DATA_KEY = "selfhost_link_ui"
PORTAL = "account.nabucasa.com"
PORTAL_LINK = re.compile(r"\[([^\]]*)\]\(\s*https?://(?:www\.)?account\.nabucasa\.com[^)]*\)")

# hass_nabucasa.const texts used by remote.py at call time (const.NAME).
TEMPLATES = {
    "MESSAGE_REMOTE_READY": (
        "Remote access through your {product} server is ready. "
        "Manage it on the [{short} remote access page](/config/cloud/remote).\n\n"
        "{product} 서버를 통한 원격 접속이 준비됐습니다. "
        "[{short} 원격 접속 화면](/config/cloud/remote)에서 관리하세요.\n\n"
        "{product}サーバー経由のリモートアクセスの準備ができました。"
        "[{short}のリモートアクセス画面](/config/cloud/remote)で管理できます。"
    ),
    "MESSAGE_REMOTE_SETUP": (
        "{product} could not create the remote access certificate. "
        "It tries again by itself and tells you when remote access is ready.\n\n"
        "{product}가 원격 접속 인증서를 만들지 못했습니다. "
        "스스로 다시 시도하고 원격 접속이 준비되면 알려 드립니다.\n\n"
        "{product}はリモートアクセス用の証明書を作成できませんでした。"
        "自動で再試行し、準備ができたらお知らせします。"
    ),
    "MESSAGE_LOAD_CERTIFICATE_FAILURE": (
        "{product} could not load the remote access certificate. "
        "It creates a new one by itself and tells you when remote access is ready.\n\n"
        "{product}가 원격 접속 인증서를 읽지 못했습니다. "
        "스스로 새로 만들고 원격 접속이 준비되면 알려 드립니다.\n\n"
        "{product}はリモートアクセス用の証明書を読み込めませんでした。"
        "自動で作り直し、準備ができたらお知らせします。"
    ),
    # Imported by auth/cognito.py and iot_base.py before the shim runs, so these
    # two are replaced by the notification hook (matched by their text).
    "MESSAGE_AUTH_FAIL": (
        "Home Assistant was signed out of your {product} server because the server no longer "
        "accepts this sign-in (for example after a password change or Sign out everywhere). "
        "[Sign in again](/config/cloud) with your {product} account.\n\n"
        "{product} 서버가 이 로그인을 더 이상 받지 않아(예: 비밀번호 변경, 모든 곳에서 로그아웃) "
        "Home Assistant가 로그아웃됐습니다. {product} 계정으로 [다시 로그인](/config/cloud)하세요.\n\n"
        "{product}サーバーがこのログインを受け付けなくなったため（パスワード変更や"
        "すべての場所からのログアウトなど）、Home Assistantはログアウトしました。"
        "{product}アカウントで[もう一度ログイン](/config/cloud)してください。"
    ),
    "MESSAGE_EXPIRATION": (
        "Your {product} server reports that this account is not active. "
        "Ask your {short} server administrator, then check the [{short} account page](/config/cloud/account).\n\n"
        "{product} 서버가 이 계정이 활성 상태가 아니라고 알려 왔습니다. "
        "{short} 서버 관리자에게 문의한 뒤 [{short} 계정 화면](/config/cloud/account)을 확인하세요.\n\n"
        "{product}サーバーから、このアカウントが有効でないという通知がありました。"
        "{short}サーバーの管理者に問い合わせてから、[{short}のアカウント画面](/config/cloud/account)を確認してください。"
    ),
}


def notice(name: str, lang: str) -> str:
    """One notice of TEMPLATES in this Core's words and one language."""
    return fill(one(TEMPLATES[name], lang))


# remote.py writes this one inline (identifier connect_remote_insecure).
INSECURE_ID = "connect_remote_insecure"
INSECURE_TEMPLATE = (
    "Remote access is off because your {product} server marked this Home Assistant "
    "as insecure. Update Home Assistant; if this notice stays, ask your {short} server administrator.\n\n"
    "{product} 서버가 이 Home Assistant를 안전하지 않다고 표시해 원격 접속이 꺼졌습니다. "
    "Home Assistant를 업데이트하고, 알림이 계속되면 {short} 서버 관리자에게 문의하세요.\n\n"
    "{product}サーバーがこのHome Assistantを安全でないと判断したため、リモートアクセスを止めました。"
    "Home Assistantを更新し、この通知が続く場合は{short}サーバーの管理者に問い合わせてください。"
)
# Titles hass-nabucasa gives its notifications.
OLD_TITLES = ("Home Assistant Cloud", "Home Assistant Link")


def install_notices(hass) -> list[str]:
    """Replace the notification texts; return warnings, never raise."""
    warnings: list[str] = []
    known: dict[str, str] = {}
    try:
        from hass_nabucasa import const  # noqa: PLC0415
    except Exception:  # noqa: BLE001 - only the wording is affected
        const = None
        warnings.append("notice_texts_unavailable:import")
    if const is not None:
        missing = []
        lang = language(hass)
        for name, template in TEMPLATES.items():
            # Our own text in either era's words (set before a Core update) and any language is ours too.
            for version in ("2026.11", "2026.12"):
                for own in (template, *(one(template, code) for code in LANGUAGES)):
                    known[fill(own, names(version)).strip()] = name
            value = getattr(const, name, None)
            if not isinstance(value, str):
                missing.append(name)
                continue
            known[value.strip()] = name
            try:
                setattr(const, name, notice(name, lang))
            except Exception:  # noqa: BLE001 - the hook below still rewrites it
                missing.append(name)
        if missing:
            warnings.append("notice_texts_unavailable:" + ",".join(missing))
    try:
        _hook(hass, known)
    except Exception as err:  # noqa: BLE001 - Core changed; texts above still apply
        _LOGGER.debug("Self-hosted Link notification hook is off: %s", err)
        warnings.append("notice_hook_unavailable")
    return warnings


def rewrite(identifier, title, message, known: dict[str, str] | None = None, lang: str = "en"):
    """The title and message Self-hosted Link shows for one notification.

    known maps the texts of a notice (the SDK's and ours) to its name in TEMPLATES.
    """
    if isinstance(title, str) and title.startswith(OLD_TITLES):
        title = TITLE
    if isinstance(message, str):
        if identifier == INSECURE_ID:
            message = fill(one(INSECURE_TEMPLATE, lang))
        elif known and message.strip() in known:
            message = notice(known[message.strip()], lang)
        elif PORTAL in message:
            # An unknown notice that points at the Nabu Casa portal: keep the text, drop the link.
            message = PORTAL_LINK.sub(r"\1", message)
    return title, message


def _hook(hass, known: dict[str, str]) -> None:
    from homeassistant.components import cloud  # noqa: PLC0415

    client = hass.data[cloud.DATA_CLOUD].client
    original = client.user_message
    if not callable(original):
        raise TypeError("user_message is not callable")
    if getattr(original, "__selfhost__", False):
        return

    def user_message(identifier, title, message, *args, **kwargs):
        try:
            title, message = rewrite(identifier, title, message, known, language(hass))
        except Exception:  # noqa: BLE001 - show Core's own text rather than nothing
            pass
        return original(identifier, title, message, *args, **kwargs)

    user_message.__selfhost__ = True
    client.user_message = user_message
    if client.user_message is not user_message:
        raise TypeError("user_message cannot be replaced")


def script_url(data: bytes) -> str:
    """A versioned URL, so a browser never keeps an older adapter."""
    return URL_PREFIX + hashlib.sha256(data).hexdigest()[:16] + ".js"


async def async_setup_frontend(hass) -> list[str]:
    """Serve the screen adapter and ask the frontend to load it; return warnings."""
    try:
        path = Path(__file__).with_name(SCRIPT)
        data = await hass.async_add_executor_job(path.read_bytes)
        url = script_url(data)
        if hass.data.get(DATA_KEY) != url:
            from homeassistant.components.http import StaticPathConfig  # noqa: PLC0415

            await hass.http.async_register_static_paths([StaticPathConfig(url, str(path), False)])
            hass.data[DATA_KEY] = url
    except Exception as err:  # noqa: BLE001 - Link keeps Home Assistant's own wording
        _LOGGER.warning("Self-hosted Link screen adapter is off: %s", err)
        return ["ui_adapter_unavailable:" + type(err).__name__]

    from homeassistant.components import frontend  # noqa: PLC0415

    def add() -> None:
        frontend.add_extra_js_url(hass, url)

    if "frontend" in hass.config.components:
        try:
            add()
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Self-hosted Link screen adapter is off: %s", err)
            return ["ui_adapter_unavailable:" + type(err).__name__]
        return []
    try:
        from homeassistant.setup import async_when_setup  # noqa: PLC0415

        async def _frontend_ready(_hass, _component) -> None:
            try:
                add()
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("Self-hosted Link screen adapter is off: %s", err)

        async_when_setup(hass, "frontend", _frontend_ready)
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Self-hosted Link screen adapter is off: %s", err)
        return ["ui_adapter_unavailable:" + type(err).__name__]
    return []
