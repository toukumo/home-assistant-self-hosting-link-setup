"""Keep this home's server recovery kit inside Home Assistant (optional, never stops Link).

The self-hosted server serves one household, and its identity (account, token
signing keys, private CA, refresh-token grants, Google links...) lives only on
that server. Once Link is signed in, this module fetches the server's recovery
kit about once a day (GET /instance/recovery_kit, the same login Link uses) and
keeps it encrypted in /config/.selfhost-cloud/recovery/, so it is part of every
Home Assistant backup. If the server is lost, its owner builds a new one from
the kit (deployment/recovery/restore_server_kit.py) and this Home Assistant
reconnects without pairing or signing in again.

Folder layout (0700):
  kit.key                 random 256-bit AES-GCM key, made once (0600)
  kit.key.bad-<UTC time>Z a kit.key of the wrong size, set aside (newest only)
  kit-<UTC time>Z-<id>.enc the last two kits (0600): MAGIC + nonce + AES-GCM ciphertext
  status.json             last success, kit time, server version, last error;
                          no secrets (the app shows one line from it)

The key sits next to the kits on purpose (option A): the kit only lets someone
act as this household's own server, and off-site Home Assistant backups are
encrypted themselves. Every failure is recorded as a code in status.json and as
a recovery_kit:<code> warning in the shim status; Link keeps running and no
notification is raised from here.
"""

from __future__ import annotations

from datetime import UTC, datetime
import hashlib
import http.client
import io
import json
import logging
import os
from pathlib import Path
import random
import re
import stat
import tarfile
import tempfile
import urllib.error
import urllib.request

_LOGGER = logging.getLogger(__name__)

FOLDER = Path(".selfhost-cloud") / "recovery"
KEY_FILE = "kit.key"
BAD_KEY_PREFIX = KEY_FILE + ".bad-"
STATUS_FILE = "status.json"
KIT_NAME = re.compile(r"kit-\d{8}T\d{12}Z-[0-9a-f]{12}\.enc")
MAGIC = b"SHLRK1\n"
AAD = b"selfhost-link-recovery-kit/1"
ENDPOINT = "/instance/recovery_kit"
KEEP = 2
MAX_KIT = 4 * 1024 * 1024
TIMEOUT = 30
FIRST_DELAY = 300
DAY = 24 * 3600
JITTER = 3 * 3600
RETRY = 6 * 3600
RATE_LIMITED_RETRY = 15 * 60
LOGIN_CHECK = 30 * 60
SCHEMA = 1
KIND = "selfhost-link-server-recovery-kit"
MEMBER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
# A kit without these cannot rebuild the server (the server's and the restore tool's set).
REQUIRED = ("account.json", "jwt-key.pem", "jwt-public.pem", "ca.pem", "ca-key.pem", "api-key.pem", "api-cert.pem")
MAX_MEMBER = 1024 * 1024
DATA_KEY = "selfhost_recovery"


class KitError(Exception):
    """One fetch failed; reason is a short stable code (status and warnings)."""

    def __init__(self, reason: str, retry_after: int | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.retry_after = retry_after


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def folder(config_dir: str) -> Path:
    return Path(config_dir) / FOLDER


def _write(path: Path, data: bytes, mode: int) -> None:
    """Replace a file atomically with the given mode; readers see old or new bytes."""
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".selfhost-")
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _ensure_folder(config_dir: str) -> Path:
    path = folder(config_dir)
    if path.is_symlink() or path.parent.is_symlink():
        raise KitError("storage_unsafe")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def read_status(config_dir: str) -> dict:
    try:
        with open(folder(config_dir) / STATUS_FILE, "rb") as stream:
            status = json.loads(stream.read(16384))
    except (OSError, ValueError):
        return {}
    return status if isinstance(status, dict) else {}


def write_status(config_dir: str, **fields) -> dict:
    """Merge fields into status.json (no secrets: times, versions, codes, the kit hash)."""
    status = read_status(config_dir)
    status.update(fields)
    status["schema"] = SCHEMA
    try:
        path = _ensure_folder(config_dir)
        _write(path / STATUS_FILE, (json.dumps(status, indent=2, sort_keys=True) + "\n").encode(), 0o644)
    except (OSError, KitError) as err:
        _LOGGER.debug("Could not record the recovery kit status: %s", err)
    return status


def load_key(path: Path) -> bytes:
    """The folder's AES key; made once. A new key makes older kits useless, so they go.

    A regular kit.key of the wrong size (a cut write, a bad restore) can never
    open a kit, so it is set aside as kit.key.bad-<UTC time> (only the newest
    such copy is kept) and a new key is made. A link, a non-regular file or an
    unreadable key stays key_invalid: the shim never replaces those.
    """
    key_path = path / KEY_FILE
    try:
        # O_NONBLOCK: a FIFO in its place must not hang the executor (refused below).
        fd = os.open(key_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        fd = None
    except OSError:  # a link (ELOOP) or an unreadable file
        raise KitError("key_invalid") from None
    if fd is not None:
        try:
            regular = stat.S_ISREG(os.fstat(fd).st_mode)
        except OSError:
            os.close(fd)
            raise KitError("key_invalid") from None
        if not regular:
            os.close(fd)
            raise KitError("key_invalid")
        with os.fdopen(fd, "rb") as stream:
            key = stream.read(64)
        if len(key) == 32:
            return key
        bad = path / f"{BAD_KEY_PREFIX}{datetime.now(UTC):%Y%m%dT%H%M%S%f}Z"
        os.replace(key_path, bad)
        for old in path.iterdir():
            if old.name.startswith(BAD_KEY_PREFIX) and old.name != bad.name:
                old.unlink()
        _LOGGER.warning("The recovery kit key had the wrong size; it was set aside as %s and a new key is made",
                        bad.name)
    key = os.urandom(32)
    _write(key_path, key, 0o600)
    for old in path.iterdir():
        if KIT_NAME.fullmatch(old.name):
            old.unlink()
    return key


def encrypt(key: bytes, data: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: PLC0415

    nonce = os.urandom(12)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, data, AAD)


def decrypt(key: bytes, blob: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: PLC0415

    if not blob.startswith(MAGIC) or len(blob) < len(MAGIC) + 12 + 16:
        raise KitError("not_a_kit")
    nonce = blob[len(MAGIC):len(MAGIC) + 12]
    return AESGCM(key).decrypt(nonce, blob[len(MAGIC) + 12:], AAD)


def content_sha256(hosts: dict, files: dict[str, str]) -> str:
    """Same as the server's recovery_kit.content_sha256."""
    canonical = json.dumps({"schema": SCHEMA, "hosts": hosts, "files": files},
                           sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def verify(data: bytes, public_key: bytes | None = None) -> dict:
    """Check a kit tar completely before keeping it; returns its manifest."""
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
            files = {}
            for info in archive.getmembers():
                # Plain regular files only: no links, devices, sparse or oversized members.
                if (info.type not in (tarfile.REGTYPE, tarfile.AREGTYPE) or getattr(info, "sparse", None)
                        or info.size > MAX_MEMBER or not MEMBER.fullmatch(info.name) or info.name in files):
                    raise KitError("invalid_kit")
                files[info.name] = archive.extractfile(info).read()
    except (tarfile.TarError, OSError, EOFError, ValueError):
        raise KitError("invalid_kit") from None
    try:
        manifest = json.loads(files.pop("manifest.json"))
        listed = manifest["files"]
        hosts = manifest["hosts"]
        if (manifest["schema"] != SCHEMA or manifest["kind"] != KIND or not isinstance(listed, dict)
                or not isinstance(hosts, dict) or set(listed) != set(files)):
            raise KitError("invalid_kit")
        digests = {name: hashlib.sha256(body).hexdigest() for name, body in files.items()}
        if any(listed[name].get("sha256") != digest for name, digest in digests.items()):
            raise KitError("invalid_kit")
        if manifest["content_sha256"] != content_sha256(hosts, digests):
            raise KitError("invalid_kit")
    except (KeyError, TypeError, AttributeError, ValueError):
        raise KitError("invalid_kit") from None
    if any(name not in files for name in REQUIRED):
        raise KitError("invalid_kit")
    if public_key is not None and files["jwt-public.pem"].strip() != public_key.strip():
        # Not the server this Home Assistant trusts: never keep it.
        raise KitError("foreign_kit")
    return manifest


def fetch(settings, token: str, previous: str | None) -> tuple[bytes | None, str | None]:
    """(kit bytes, header digest), or (None, previous) when unchanged."""
    from .selfhost_login import open_no_redirect  # noqa: PLC0415

    headers = {"Authorization": "Bearer " + token, "Accept": "application/x-tar"}
    if previous:
        headers["If-None-Match"] = '"' + previous + '"'
    request = urllib.request.Request(settings.url + ENDPOINT, headers=headers)
    try:
        # Never follows a redirect: the bearer token goes to the configured server only (a 30x is http_30x).
        with open_no_redirect(request, context=settings.tls, timeout=TIMEOUT) as response:
            data = response.read(MAX_KIT + 1)
            digest = response.headers.get("X-Selfhost-Kit-Sha256")
    except urllib.error.HTTPError as err:
        err.close()
        if err.code == 304:
            return None, previous
        reason = {401: "unauthorized", 403: "unauthorized", 404: "not_supported", 405: "not_supported",
                  429: "rate_limited", 501: "not_supported", 503: "server_unavailable"}.get(err.code)
        retry = None
        if err.code == 429:
            try:
                retry = min(3600, max(1, int(str((err.headers or {}).get("Retry-After", "")).strip())))
            except (TypeError, ValueError, AttributeError):
                retry = None
        raise KitError(reason or f"http_{err.code}", retry) from None
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException):
        raise KitError("unreachable") from None
    if len(data) > MAX_KIT:
        raise KitError("too_large")
    return data, digest


def store(config_dir: str, data: bytes) -> str:
    """Encrypt and keep a verified kit; drop all but the newest KEEP. Returns its file name."""
    path = _ensure_folder(config_dir)
    key = load_key(path)
    digest = hashlib.sha256(data).hexdigest()
    name = f"kit-{datetime.now(UTC):%Y%m%dT%H%M%S%f}Z-{digest[:12]}.enc"
    _write(path / name, encrypt(key, data), 0o600)
    kits = sorted(item.name for item in path.iterdir() if KIT_NAME.fullmatch(item.name))
    for old in kits[:-KEEP]:
        (path / old).unlink()
    return name


def _shim_warning(config_dir: str, code: str | None) -> None:
    """Show the last failure as a soft warning in the shim status (cleared on success).

    Goes through selfhost_guard.set_warning, which shares the status file lock
    with the connection monitor's update_status, so neither loses the other's write.
    """
    from . import selfhost_guard  # noqa: PLC0415

    selfhost_guard.set_warning(config_dir, "recovery_kit", f"recovery_kit:{code}" if code else None)


def run_once(config_dir: str, token: str) -> dict:
    """Fetch, check and keep one kit (executor). Returns the new status; never raises."""
    from . import selfhost_guard  # noqa: PLC0415

    status = read_status(config_dir)
    checked = now_iso()
    fields = {"last_check": checked, "retry_after": None}
    if not status.get("first_check"):
        fields["first_check"] = checked
    try:
        try:
            settings = selfhost_guard.load_settings(config_dir)
        except Exception:  # noqa: BLE001 - Link checked these at start; a change is a soft error
            raise KitError("settings_unavailable") from None
        previous = status.get("content_sha256") if status.get("kit_file") and (
            folder(config_dir) / str(status["kit_file"])).is_file() else None
        data, digest = fetch(settings, token, previous)
        if data is not None:
            manifest = verify(data, settings.public_key)
            if digest is not None and digest != manifest["content_sha256"]:
                raise KitError("invalid_kit")
            try:
                name = store(config_dir, data)
            except OSError:
                raise KitError("storage_failed") from None
            fields.update(kit_file=name, content_sha256=manifest["content_sha256"],
                          kit_created_at=str(manifest.get("created_at", ""))[:40],
                          server_version=str(manifest.get("server_version", ""))[:80],
                          files=len(manifest["files"]))
        fields.update(state="ok", last_success=checked, last_error=None, unchanged=data is None)
        code = None
    except KitError as err:
        fields.update(state="error", last_error=err.reason, retry_after=err.retry_after)
        code = err.reason
    except Exception as err:  # noqa: BLE001 - never disturb Link
        fields.update(state="error", last_error=f"unexpected:{type(err).__name__}")
        code = fields["last_error"]
    status = write_status(config_dir, **fields)
    try:
        _shim_warning(config_dir, code)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Could not record the recovery kit warning: %s", err)
    return status


def first_delay(status: dict, now: float | None = None) -> float:
    """Seconds until the first fetch after a start: soon, unless today's kit is there."""
    now = time_now() if now is None else now
    try:
        last = datetime.fromisoformat(str(status.get("last_success"))).timestamp()
    except (TypeError, ValueError):
        last = None
    if status.get("state") == "ok" and last is not None and 0 <= now - last < DAY:
        return DAY - (now - last) + random.uniform(0, JITTER)
    return FIRST_DELAY + random.uniform(0, FIRST_DELAY)


def next_delay(status: dict) -> float:
    if status.get("state") == "ok":
        return DAY + random.uniform(0, JITTER)
    if status.get("last_error") == "rate_limited":
        retry = status.get("retry_after")
        if type(retry) is int and retry > 0:
            return retry + random.uniform(1, 30)
        return RATE_LIMITED_RETRY + random.uniform(0, 300)
    return RETRY + random.uniform(0, 1800)


def time_now() -> float:
    return datetime.now(UTC).timestamp()


def token_hash(cloud) -> str | None:
    """Hash of Link's refresh token: a new login means a new token, so the kit is stale."""
    token = getattr(cloud, "refresh_token", None)
    return hashlib.sha256(token.encode()).hexdigest() if isinstance(token, str) and token else None


async def async_start(hass, get_cloud) -> list[str]:
    """Schedule the fetches; returns warnings for the start status and never raises into Link.

    The task wakes every LOGIN_CHECK. It fetches when the daily fetch is due, or
    at once when Link's refresh token changed since the last good fetch (a new
    sign-in or a password reset: the server's grants changed and the kit held in
    Home Assistant would bring back the old ones). A 429 waits for Retry-After.
    """
    from homeassistant.helpers.event import async_call_later  # noqa: PLC0415

    if hass.data.get(DATA_KEY):
        return []
    hass.data[DATA_KEY] = True
    config_dir = hass.config.config_dir
    # In memory only: "token" is the refresh-token hash of the last good fetch.
    state = {"running": False, "due": 0.0, "token": None}

    def schedule(delay: float) -> None:
        async_call_later(hass, min(LOGIN_CHECK, max(60.0, delay)), run)

    async def run(*_args) -> None:
        if state["running"]:
            return
        state["running"] = True
        wait = None
        try:
            cloud = get_cloud()
            if cloud.is_logged_in is not True:
                wait = LOGIN_CHECK
                return  # Link is signed out: look again later, nothing to report.
            now = time_now()
            changed = state["token"] is not None and token_hash(cloud) != state["token"]
            if not changed and now < state["due"]:
                return
            if changed and now < state.get("not_before", 0.0):
                return  # rate limited: Retry-After not over yet
            try:
                await cloud.auth.async_check_token()
                token = cloud.id_token
                if not isinstance(token, str) or not token:
                    raise ValueError("no token")
            except Exception:  # noqa: BLE001 - Link itself handles its login
                status = await hass.async_add_executor_job(
                    lambda: write_status(config_dir, state="error", last_error="token_unavailable",
                                         last_check=now_iso()))
                await hass.async_add_executor_job(_shim_warning, config_dir, "token_unavailable")
            else:
                seen = token_hash(cloud)
                status = await hass.async_add_executor_job(run_once, config_dir, token)
                if status.get("state") == "ok":
                    state["token"] = seen
            delay = next_delay(status)
            state["due"] = time_now() + delay
            state["not_before"] = state["due"] if status.get("last_error") == "rate_limited" else 0.0
        except Exception as err:  # noqa: BLE001 - never disturb Link
            _LOGGER.debug("Recovery kit check failed: %s", err)
            state["due"] = time_now() + RETRY
        finally:
            state["running"] = False
            schedule(wait if wait is not None else state["due"] - time_now())

    try:
        status = await hass.async_add_executor_job(read_status, config_dir)
    except Exception:  # noqa: BLE001
        status = {}
    delay = first_delay(status)
    state["due"] = time_now() + delay
    schedule(delay)
    # The start status is written fresh; keep a failure that is still the latest result.
    if status.get("state") == "error" and isinstance(status.get("last_error"), str) and status["last_error"]:
        return [f"recovery_kit:{status['last_error'][:60]}"]
    return []