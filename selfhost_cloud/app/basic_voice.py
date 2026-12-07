"""Basic voice: a working Link voice for homes that have none.

When this home has no local_voice (no voice services of its own), the app
installs and starts the official Whisper (core_whisper, speech-to-text) and
Piper (core_piper, text-to-speech) apps from Home Assistant's own app store,
waits until both answer, warms them up and then points Link voice at them:
local_voice = tcp://core-whisper:10300 / tcp://core-piper:10200, saved the
same way as the voice fields on the app page (Home Assistant restarts once).
Speech is slow and simple; it only makes sure Link voice is never a broken
choice.

Rules:
- A local_voice the owner set is never changed. Saving the voice fields by
  hand replaces Basic voice; clearing them by hand keeps it off until the
  app option basic_voice is turned off and on again.
- Options are written only for apps this setup installed itself. Apps the
  owner installed are only started (if stopped) and used as they are.
- An app the owner stops or removes later is reported on the app page and
  left alone: no restart, no reinstall.
- The preferred assistant is changed only when it has no speech-to-text, and
  then only to the Link assistant (found by its engines, never by name).
- Every step is saved in .selfhost-cloud/basic_voice.json, so an app restart
  resumes where it stopped. A failed step is recorded and retried later with
  a growing pause; Link itself never depends on it.
- The app option basic_voice (on by default) turns all of this off; turning
  it off on a home that uses Basic voice clears local_voice once (one
  restart) and leaves the apps installed. The option is read from
  Supervisor, so saving it counts without an app restart.
- Setup needs room for both apps plus 2 GB to spare, and a machine with at
  least 2 GB of memory; it never installs on less.
- The two app names saved by hand on the app page are the owner's own voice
  services, never Basic voice.
"""

from __future__ import annotations

from datetime import UTC, datetime
import importlib.util
import json
import os
from pathlib import Path
import re
import socket
import tempfile
import time

import connection
from connection import MANAGED_VOICE

WHISPER, PIPER = "core_whisper", "core_piper"
SLUGS = (WHISPER, PIPER)
APP_NAMES = {WHISPER: "Whisper", PIPER: "Piper"}
ARCHES = frozenset({"aarch64", "amd64"})
# Unpacked image sizes in GB (amd64: app-whisper 3.7.1 about 3.0, app-piper 2.5.5 about 0.7),
# and what must stay free afterwards for Home Assistant's database, backups and updates.
APP_DISK_GB = {WHISPER: 3.1, PIPER: 0.7}
SPARE_DISK_GB = 2.0
# Whisper and Piper add about 0.5 GB of memory: 2 GB machines or larger (a 2 GB board reports about 1.8).
MIN_MEMORY_GB = 1.5
UNSUPPORTED_RECHECK_SECONDS = 86400
# How often a working Basic voice looks again at the languages in use and Piper's voices
# (the app page shows a language Piper cannot speak); hourly while one is missing, so the
# note goes soon after the owner turns the language on in Piper's options.
LANGUAGE_RECHECK_SECONDS = 86400
MISSING_VOICE_RECHECK_SECONDS = 3600
LIVE_OPTION_SECONDS = 20
INSTALL_SECONDS = 3600
READY_SECONDS = 1800
RETRY_SECONDS = (600, 1800, 3600, 3 * 3600, 6 * 3600)
LINK_STT, LINK_TTS = "stt.home_assistant_cloud", "tts.home_assistant_cloud"
STEPS = ("install", "options", "start", "ready", "warm", "apply")
# Light and multilingual: about 225 MB of memory, a 41 MB model, every language.
WHISPER_OPTIONS = {"model": "tiny-int8", "stt_library": "faster-whisper"}
APP_SETTINGS = {"boot": "auto", "watchdog": True, "auto_update": True}
JOB_ID = re.compile(r"[0-9a-f]{32}")
LANGUAGE = re.compile(r"[a-z]{2,3}")
# Languages the Whisper app's language option offers (besides auto).
WHISPER_LANGUAGES = frozenset(
    "af am ar as az ba be bg bn bo br bs ca cs cy da de el en es et eu fa fi fo fr gl gu ha haw he hi hr ht hu "
    "hy id is it ja jw ka kk km kn ko la lb ln lo lt lv mg mi mk ml mn mr ms mt my ne nl nn no oc pa pl ps pt "
    "ro ru sa sd si sk sl sn so sq sr su sv sw ta te tg th tk tl tr tt uk ur uz vi yi yo zh yue".split())
WARM_TEXT = {"ja": "はい", "ko": "네", "zh": "好"}


class StepError(Exception):
    """A step failed; code is a short stable reason for the app page."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def when(value) -> datetime | None:
    """A time with its zone from an ISO string; None when it is not one."""
    try:
        moment = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else None


def age(value) -> float:
    try:
        return (datetime.now(UTC) - datetime.fromisoformat(str(value))).total_seconds()
    except (TypeError, ValueError):
        return float("inf")


def base_language(tag) -> str | None:
    if not isinstance(tag, str):
        return None
    base = re.split(r"[-_]", tag.strip(), maxsplit=1)[0].lower()
    return base if LANGUAGE.fullmatch(base) else None


def languages_in_use(result, fallback=None) -> list[str]:
    """Base languages of the preferred and the Link assistants (or Home Assistant's language).

    result is Core's assist_pipeline/pipeline/list answer; the first language is the main one.
    """
    pipelines = result.get("pipelines") if isinstance(result, dict) else None
    pipelines = [item for item in pipelines if isinstance(item, dict)] if isinstance(pipelines, list) else []
    preferred = result.get("preferred_pipeline") if isinstance(result, dict) else None
    chosen = [item for item in pipelines if item.get("id") == preferred]
    chosen += [item for item in pipelines if item not in chosen
               and (item.get("stt_engine") == LINK_STT or item.get("tts_engine") == LINK_TTS)]
    found: list[str] = []
    for item in chosen:
        for key in ("stt_language", "tts_language", "language"):
            base = base_language(item.get(key))
            if base and base not in found:
                found.append(base)
    if not found:
        base = base_language(fallback)
        found = [base] if base else []
    return found[:8] or ["en"]


def default_pipeline(result) -> tuple[str, str | None]:
    """("keep", None) when the preferred assistant has speech-to-text, ("set", id) of the Link
    assistant when it has none, ("wait", None) while there is no Link assistant yet."""
    pipelines = result.get("pipelines") if isinstance(result, dict) else None
    pipelines = [item for item in pipelines if isinstance(item, dict)] if isinstance(pipelines, list) else []
    preferred = result.get("preferred_pipeline") if isinstance(result, dict) else None
    current = next((item for item in pipelines if item.get("id") == preferred), None)
    if current is not None and current.get("stt_engine"):
        return "keep", None
    link = [item for item in pipelines if item.get("stt_engine") == LINK_STT and item.get("tts_engine") == LINK_TTS
            and isinstance(item.get("id"), str)]
    if not link:
        return "wait", None
    return "set", link[0]["id"]


# ----- Wyoming, plain sockets (the app has no Wyoming library)
def _exact(stream, size: int) -> bytes:
    data = stream.read(size)
    if len(data) != size:
        raise OSError("connection closed")
    return data


def wyoming_exchange(uri: str, events: list, until: set, timeout: float, budget: int = 16 * 1024 ** 2) -> dict:
    """Send events ((header, payload) pairs) and read answers until one of the types in until."""
    deadline = time.monotonic() + timeout
    with socket.create_connection(connection.voice_address(uri), timeout=min(timeout, 30)) as sock:
        for header, payload in events:
            if payload:
                header = {**header, "payload_length": len(payload)}
            sock.sendall(json.dumps(header).encode() + b"\n" + (payload or b""))
        stream = sock.makefile("rb")
        total = 0
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("no answer in time")
            sock.settimeout(remaining)
            line = stream.readline(1024 * 1024 + 1)
            if not line:
                raise OSError("connection closed")
            header = json.loads(line)
            if not isinstance(header, dict) or not isinstance(header.get("type"), str):
                raise ValueError("not a Wyoming event")
            data = header.get("data") if isinstance(header.get("data"), dict) else {}
            for key in ("data_length", "payload_length"):
                size = header.get(key) or 0
                if type(size) is not int or not 0 <= size <= budget:
                    raise ValueError("bad Wyoming frame")
                total += size
                if total > budget:
                    raise ValueError("too much data")
                if size and key == "data_length":
                    extra = json.loads(_exact(stream, size))
                    data = {**data, **extra} if isinstance(extra, dict) else data
                elif size:
                    _exact(stream, size)
            if header["type"] == "error":
                raise ValueError("Wyoming error: " + str(data.get("text", ""))[:80])
            if header["type"] in until:
                return {"type": header["type"], "data": data}


def warm_tts(uri: str, voice: str, text: str, timeout: float = 300) -> None:
    """Speak once with a voice (its first use downloads it)."""
    wyoming_exchange(uri, [({"type": "synthesize", "data": {"text": text, "voice": {"name": voice}}}, None)],
                     {"audio-stop"}, timeout)


def warm_stt(uri: str, language: str, timeout: float = 900) -> None:
    """Transcribe one second of silence (the first request loads the model)."""
    audio = {"rate": 16000, "width": 2, "channels": 1}
    wyoming_exchange(uri, [({"type": "transcribe", "data": {"language": language}}, None),
                           ({"type": "audio-start", "data": audio}, None),
                           ({"type": "audio-chunk", "data": audio}, bytes(32000)),
                           ({"type": "audio-stop", "data": {}}, None)], {"transcript"}, timeout)


def memory_gb(path: str = "/proc/meminfo") -> float | None:
    """The machine's total memory in GB (the app sees the host's); None when unknown."""
    try:
        with open(path, encoding="ascii") as stream:
            for line in stream:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) / 1024 ** 2
    except (OSError, ValueError, IndexError):
        return None
    return None


def load_voice_rules(bundle: Path):
    """The shim's selfhost_voice.py (bundled with the app): one table of Piper voices for both."""
    spec = importlib.util.spec_from_file_location("selfhost_voice_rules", Path(bundle) / "selfhost_voice.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BasicVoice:
    """The Basic voice step machine; run() is called by the app's watch thread."""

    def __init__(self, manager, command=None) -> None:
        self.manager = manager
        self.path = Path(manager.journal) / "basic_voice.json"
        # The owner's own choice, written only by manual() (from the app page), so a long
        # pass of run() can never overwrite it.
        self.choice_path = Path(manager.journal) / "basic_voice_choice.json"
        self._command = command
        self._rules = None
        # Network helpers; tests replace them.
        self.describe = connection.describe
        self.warm_tts = warm_tts
        self.warm_stt = warm_stt
        self.memory_gb = memory_gb
        self._live = None  # (when, the option as Supervisor has it)

    # ----- state
    @staticmethod
    def _read(path: Path) -> dict:
        try:
            value = json.loads(path.read_text())
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    @staticmethod
    def _write(path: Path, value: dict) -> None:
        if not path.parent.is_dir():
            return  # not connected (the journal is made at install)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".selfhost-")
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write((json.dumps(value, indent=2) + "\n").encode())
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, 0o644)
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def load(self) -> dict:
        return self._read(self.path)

    def save(self, state: dict) -> None:
        state["updated"] = now()
        self._write(self.path, state)

    def choice(self) -> dict:
        return self._read(self.choice_path)

    def declined(self) -> bool:
        return bool(self.choice().get("declined"))

    def own_names(self) -> bool:
        """The owner saved the two app names by hand: their own voice services, not Basic voice."""
        return bool(self.choice().get("own"))

    def is_basic(self, voice) -> bool:
        return voice == MANAGED_VOICE and not self.own_names()

    def _set_declined(self, value: bool) -> None:
        """Only under the manager's lock (manual() and _apply() write the choice under it, too)."""
        choice = self.choice()
        if bool(choice.get("declined")) != value:
            choice.pop("declined", None)
            self._write(self.choice_path, {"declined": now()} if value else choice)

    def enabled(self) -> bool:
        """The app option basic_voice (Settings > Apps > Self-hosted Link > Configuration); on by default.

        Supervisor's saved options count at once: it rewrites options.json only when the app
        starts, so options.json is just the fallback when Supervisor does not answer.
        """
        live = self._live_option()
        if live is not None:
            return live
        try:
            options = json.loads((Path(self.manager.data) / "options.json").read_text())
        except (OSError, ValueError):
            return True
        return not (isinstance(options, dict) and options.get("basic_voice") is False)

    def _live_option(self) -> bool | None:
        if self._live is not None and time.monotonic() - self._live[0] < LIVE_OPTION_SECONDS:
            return self._live[1]
        try:
            options = self.manager.supervisor.app_info().get("options")
        except Exception:  # noqa: BLE001 - options.json instead
            options = None
        value = options.get("basic_voice") if isinstance(options, dict) else None
        self._live = (time.monotonic(), value if isinstance(value, bool) else None)
        return self._live[1]

    def rules(self):
        if self._rules is None:
            self._rules = load_voice_rules(self.manager.bundle)
        return self._rules

    def command(self, message: dict):
        if self._command is None:
            from admin import core_command  # noqa: PLC0415

            self._command = core_command
        return self._command(message)

    # ----- what the app page and the manager read (no network)
    def status(self) -> dict:
        state, voice = self.load(), self.manager.voice()
        basic = self.is_basic(voice)
        if voice and not basic:
            return {"state": "own"}
        if not self.enabled():
            return {"state": "off"}
        if basic:
            stopped = [APP_NAMES[slug] for slug in SLUGS if (state.get("addons") or {}).get(slug) not in
                       (None, "started", "startup")]
            if stopped:
                return {"state": "stopped", "apps": stopped}
            shim = self.manager.shim_status() or {}
            # Home Assistant restarted after the switch (its status is newer) and voice did not start.
            updated, applied = when(shim.get("updated")), when(state.get("applied_at"))
            if shim.get("state") == "running" and shim.get("voice") != "on" and updated is not None \
                    and (applied is None or updated > applied):
                return {"state": "voice_failed", "voice": str(shim.get("voice") or "off")[:80]}
            return {"state": "ready", "languages": state.get("languages") or [],
                    "no_voice": state.get("no_voice") or []}
        if self.declined():
            return {"state": "declined"}
        if state.get("step") == "unsupported":
            return {"state": "unsupported", "reason": state.get("unsupported") or "arch"}
        if state.get("error"):
            return {"state": "error", "error": state["error"], "retry_at": state.get("retry_at")}
        if state.get("step") in STEPS:
            result = {"state": "installing", "step": state["step"], "waiting": state.get("waiting")}
            if state.get("waiting") == "low_disk":
                result["need_gb"] = state.get("need_gb")
            return result
        return {"state": "waiting", "reason": "start"}

    def manual(self, voice) -> None:
        """The owner saved the voice fields on the app page (manager.set_voice, under its lock).

        Cleared by hand: Basic voice stays off until the option is turned off and on again.
        The two app names saved by hand are the owner's own services: Basic voice never clears them.
        """
        if voice is None:
            value = {"declined": now()}
        elif voice == MANAGED_VOICE:
            value = {"own": now()}
        else:
            value = {}
        if set(value) != set(self.choice()):
            self._write(self.choice_path, value)

    # ----- one pass
    def run(self) -> bool:
        """Advance Basic voice; True when the next pass should come soon."""
        manager = self.manager
        if not manager.installed() or manager.paused():
            return False
        state = self.load()
        voice = manager.voice()
        managed = self.is_basic(voice)
        if not self.enabled():
            if self.declined() and manager.lock.acquire(blocking=False):
                try:
                    self._set_declined(False)  # turning the option off and on again starts over
                finally:
                    manager.lock.release()
            if managed:
                if age(state.get("retry_at")) < 0:
                    return False
                return self._apply(state, None)
            changed = False
            if state.get("step") in STEPS or state.get("step") == "unsupported":
                state["step"], changed = "off", True  # an unsupported home is checked again, too
            for key in ("error", "waiting", "retry_at", "arch_ok"):
                changed = state.pop(key, None) is not None or changed
            if changed:
                self.save(state)
            return False
        if voice is not None and not managed:
            return False  # the owner's own voice services: Basic voice is never used here
        if managed:
            return self._watch(state)
        if self.declined():
            return False
        if state.get("step") == "unsupported" and age(state.get("checked")) < UNSUPPORTED_RECHECK_SECONDS:
            return False  # looked at again once a day (a Home Assistant update may change it)
        if state.get("step") not in STEPS:
            # Apps an earlier setup installed and configured count as the owner's now: they keep
            # whatever options they have. An app this setup installs again gets its options again.
            configured = state.get("configured") or []
            state.update(step="install", failures=0, since=now(),
                         ours=[slug for slug in state.get("ours") or [] if slug not in configured])
            for key in ("error", "retry_at", "warmed", "stt_warm", "languages", "languages_at", "voices", "no_voice",
                        "configured",
                        "installing", "pipeline_done", "arch_ok", "unsupported", "checked", "need_gb",
                        "applied_at"):
                state.pop(key, None)
            self.save(state)
        if age(state.get("retry_at")) < 0:
            return False
        if state.pop("error", None) is not None:
            state["since"] = now()  # a retry gets the step's full time again
            self.save(state)  # trying again now (the pause keeps growing until a step succeeds)
        try:
            return self._advance(state)
        except StepError as err:
            return self._failed(state, err.code)

    def _failed(self, state: dict, code: str) -> bool:
        failures = int(state.get("failures") or 0) + 1
        pause = RETRY_SECONDS[min(failures, len(RETRY_SECONDS)) - 1]
        state.update(error=code[:80], failures=failures,
                     retry_at=datetime.fromtimestamp(time.time() + pause, UTC).isoformat(timespec="seconds"))
        state.pop("waiting", None)
        self.save(state)
        return False

    def _wait(self, state: dict, reason: str, soon: bool = False) -> bool:
        if state.get("waiting") != reason:
            state["waiting"] = reason
            self.save(state)
        return soon

    def _unsupported(self, state: dict, reason: str) -> bool:
        """Never installed here (arch, memory, or the store says no); looked at again daily."""
        state.update(step="unsupported", unsupported=reason, checked=now())
        state.pop("waiting", None)
        self.save(state)
        return False

    def _advance(self, state: dict) -> bool:
        if not state.get("arch_ok"):
            try:
                arch = self.manager.supervisor.supervisor_info().get("arch")
            except Exception:  # noqa: BLE001 - asked again next pass
                raise StepError("supervisor_unavailable") from None
            if arch not in ARCHES:
                return self._unsupported(state, "arch")
            memory = self.memory_gb()
            if memory is not None and memory < MIN_MEMORY_GB:
                return self._unsupported(state, "memory")
            state["arch_ok"] = True
        status = self.manager.shim_status() or {}
        if status.get("state") != "running":
            return self._wait(state, "link")
        if status.get("voice_names") != 1:
            return self._wait(state, "shim_update")
        if status.get("voice") != "off":
            return self._wait(state, "voice_state")
        for _ in range(len(STEPS) + 1):
            step = state.get("step")
            outcome = getattr(self, "_step_" + step)(state)
            if outcome != "next":
                return outcome == "soon"
            index = STEPS.index(step)
            if index + 1 >= len(STEPS):
                return True
            state.update(step=STEPS[index + 1], since=now())
            for key in ("error", "waiting"):
                state.pop(key, None)
            state["failures"] = 0
            self.save(state)
        return True

    # ----- steps: each returns "next", "soon" (look again shortly) or "idle"
    def _busy(self) -> bool:
        try:
            return bool(self.manager.supervisor.busy())
        except Exception:  # noqa: BLE001
            return True

    def _step_install(self, state: dict) -> str:
        supervisor = self.manager.supervisor
        installing = state.setdefault("installing", {})
        ours = state.setdefault("ours", [])
        stores = {}
        for slug in SLUGS:
            try:
                stores[slug] = supervisor.store_addon(slug)
            except Exception:  # noqa: BLE001
                raise StepError(f"store_unavailable:{slug}") from None
        for slug in SLUGS:
            store = stores[slug]
            if store.get("installed") is True:
                installing.pop(slug, None)
                continue
            if store.get("available") is False:
                self._unsupported(state, "store")
                return "idle"
            pending = installing.get(slug)
            if isinstance(pending, dict):
                job = pending.get("job")
                if isinstance(job, str) and JOB_ID.fullmatch(job):
                    try:
                        info = supervisor.job(job)
                    except Exception:  # noqa: BLE001 - the store answer decides
                        info = {}
                    if info.get("done") is True and info.get("errors"):
                        installing.pop(slug, None)
                        self.save(state)
                        raise StepError(f"install_failed:{slug}")
                if age(pending.get("at")) > INSTALL_SECONDS:
                    installing.pop(slug, None)
                    self.save(state)
                    raise StepError(f"install_timeout:{slug}")
                self._wait(state, "installing")
                return "soon"
            # Room for every app still to install plus some to spare, looked at before each one.
            need = round(SPARE_DISK_GB + sum(APP_DISK_GB[item] for item in SLUGS
                                             if stores[item].get("installed") is not True), 1)
            try:
                disk = float(supervisor.host_info().get("disk_free"))
            except Exception:  # noqa: BLE001
                disk = None
            if disk is not None and disk < need:
                if state.get("need_gb") != need:
                    state["need_gb"] = need
                    self.save(state)
                self._wait(state, "low_disk")
                return "idle"
            state.pop("need_gb", None)
            if self._busy():
                self._wait(state, "busy")
                return "soon"
            configured = state.get("configured")
            if isinstance(configured, list) and slug in configured:
                configured.remove(slug)  # installed again: it gets its options again
            if slug not in ours:
                ours.append(slug)  # recorded before asking, so a crash cannot lose it
            installing[slug] = {"at": now(), "job": None}
            self.save(state)
            try:
                job = supervisor.install_addon(slug)
            except Exception as err:  # noqa: BLE001
                if re.search(r"\(\d{3}\)$", str(err)):
                    installing.pop(slug, None)
                    ours.remove(slug)  # refused: if the owner installs it meanwhile, it is theirs
                    self.save(state)
                    raise StepError(f"install_failed:{slug}") from None
                job = None  # timed out or cut off: Supervisor may still be installing
            installing[slug]["job"] = job
            state["waiting"] = "installing"
            self.save(state)
            return "soon"
        state.pop("installing", None)
        return "next"

    def _languages(self, state: dict) -> list[str]:
        if not state.get("languages"):
            try:
                result = self.command({"type": "assist_pipeline/pipeline/list"})
            except Exception:  # noqa: BLE001 - Home Assistant's own language instead
                result = None
            fallback = None
            if not isinstance(result, dict) or not isinstance(result.get("pipelines"), list):
                result = None
                config = self.manager.supervisor.core_config() or {}
                # Still starting, Home Assistant answers its own language before the assistants load.
                fallback = config.get("language") if config.get("state") == "RUNNING" else None
                if not base_language(fallback):
                    # Home Assistant does not answer (it restarts after an app update, for one):
                    # never keep a guess, it would pick the apps' languages. Asked again later.
                    raise StepError("core_unavailable")
            state["languages"] = languages_in_use(result, fallback)
            state["languages_at"] = now()
            self.save(state)
        return state["languages"]

    def options_for(self, slug: str, languages: list[str]) -> dict:
        main = languages[0]
        if slug == WHISPER:
            language = "no" if main == "nb" else main
            return {**WHISPER_OPTIONS, "language": language if language in WHISPER_LANGUAGES else "auto"}
        options = {"enable_japanese": "ja" in languages}
        voice = self.rules().PIPER_VOICES.get(main)
        if voice:
            options["voice"] = voice
        return options

    def _step_options(self, state: dict) -> str:
        supervisor = self.manager.supervisor
        configured = state.setdefault("configured", [])
        languages = self._languages(state)
        for slug in state.get("ours") or []:
            if slug in configured or slug not in SLUGS:
                continue  # an app the owner installed keeps its options
            if self._busy():
                self._wait(state, "busy")
                return "soon"
            try:
                current = supervisor.addon_info(slug).get("options")
                merged = {**(current if isinstance(current, dict) else {}), **self.options_for(slug, languages)}
                supervisor.set_addon_options(slug, {"options": merged, **APP_SETTINGS})
            except Exception:  # noqa: BLE001
                raise StepError(f"options_failed:{slug}") from None
            configured.append(slug)
            self.save(state)
        return "next"

    def _step_start(self, state: dict) -> str:
        supervisor = self.manager.supervisor
        for slug in SLUGS:
            try:
                running = supervisor.addon_info(slug).get("state") in ("started", "startup")
            except Exception:  # noqa: BLE001
                raise StepError(f"start_failed:{slug}") from None
            if running:
                continue
            if self._busy():
                self._wait(state, "busy")
                return "soon"
            try:
                supervisor.start_addon(slug)
            except Exception:  # noqa: BLE001
                raise StepError(f"start_failed:{slug}") from None
        return "next"

    def _step_ready(self, state: dict) -> str:
        try:
            stt = self.describe(MANAGED_VOICE["stt"])
            tts = self.describe(MANAGED_VOICE["tts"])
            ready = bool(stt.get("asr")) and bool(tts.get("tts"))
        except (OSError, ValueError):
            ready, tts = False, {}
        if not ready:
            # Whisper downloads its model before it listens.
            if age(state.get("since")) > READY_SECONDS:
                raise StepError("not_ready")
            self._wait(state, "starting")
            return "soon"
        rules = self.rules()
        catalog = rules.catalog_from_info(tts)
        voices = {language: rules.pick_voice(language, catalog) for language in self._languages(state)}
        state["voices"] = {language: name for language, name in voices.items() if name}
        state["no_voice"] = [language for language, name in voices.items() if not name]
        return "next"

    def _step_warm(self, state: dict) -> str:
        languages = self._languages(state)
        if not state.get("stt_warm"):
            try:
                self.warm_stt(MANAGED_VOICE["stt"], languages[0])
            except (OSError, ValueError):
                raise StepError("warm_failed:stt") from None
            state["stt_warm"] = True
            self.save(state)
        warmed = state.setdefault("warmed", [])
        for language, voice in (state.get("voices") or {}).items():
            if language in warmed:
                continue
            try:
                self.warm_tts(MANAGED_VOICE["tts"], voice, WARM_TEXT.get(language, "OK"))
            except (OSError, ValueError):
                if language == languages[0]:
                    raise StepError(f"warm_failed:tts:{language}") from None
                state.setdefault("no_voice", []).append(language)  # other languages are not worth failing
            warmed.append(language)
            self.save(state)
        return "next"

    def _step_apply(self, state: dict) -> str:
        return "soon" if self._apply(state, dict(MANAGED_VOICE)) else "idle"

    def _apply(self, state: dict, value) -> bool:
        """Save local_voice (Basic voice, or none) under the manager's lock; Core restarts once."""
        manager = self.manager
        if not manager.lock.acquire(blocking=False):
            return True  # another action runs; soon again
        try:
            if not manager.installed() or manager.paused():
                return False
            current = manager.voice()
            if value is None:
                if current != MANAGED_VOICE or self.own_names():
                    return False
            else:
                status = manager.shim_status() or {}
                if current is not None or not self.enabled() or self.declined() \
                        or status.get("voice_names") != 1:
                    return False
            if self._busy():
                # The shim reads voice at start: never save without the restart; wait, never fail.
                return self._wait(state, "busy", soon=True)
            try:
                manager._apply_voice_locked(value)
            except Exception as err:  # noqa: BLE001 - nothing was kept
                return self._failed(state, str(getattr(err, "reason", type(err).__name__)))
            state.pop("waiting", None)
            state["step"] = "applied" if value else "off"
            if value is None:
                state.pop("addons", None)
            else:
                state["applied_at"] = now()
                if self.choice():
                    self._write(self.choice_path, {})  # Basic voice now (the lock is held)
            self.save(state)
            return True
        finally:
            manager.lock.release()

    # ----- after the switch: default assistant and a look at the apps
    def _recheck_languages(self, state: dict) -> bool:
        """Look again at the languages in use and Piper's voices; only the app page uses them now."""
        try:
            result = self.command({"type": "assist_pipeline/pipeline/list"})
            if not isinstance(result, dict) or not isinstance(result.get("pipelines"), list):
                return False
            info = self.describe(MANAGED_VOICE["tts"])
        except Exception:  # noqa: BLE001 - Home Assistant or Piper busy; tried again next pass
            return False
        rules = self.rules()
        catalog = rules.catalog_from_info(info)
        voices = {language: rules.pick_voice(language, catalog) for language in languages_in_use(result)}
        state.update(languages=list(voices), voices={language: name for language, name in voices.items() if name},
                     no_voice=[language for language, name in voices.items() if not name], languages_at=now())
        return True

    def _watch(self, state: dict) -> bool:
        changed = False
        for key in ("error", "waiting", "retry_at"):
            changed = state.pop(key, None) is not None or changed
        if state.get("step") != "done":
            state["step"], changed = "done", True
        status = self.manager.shim_status() or {}
        if status.get("voice") == "on" and not state.get("pipeline_done"):
            try:
                result = self.command({"type": "assist_pipeline/pipeline/list"})
                decision, pipeline = default_pipeline(result)
                if decision == "set":
                    self.command({"type": "assist_pipeline/pipeline/set_preferred", "pipeline_id": pipeline})
                if decision in ("set", "keep"):
                    state["pipeline_done"], changed = (decision, now()), True
            except Exception:  # noqa: BLE001 - tried again next pass
                pass
        recheck = MISSING_VOICE_RECHECK_SECONDS if state.get("no_voice") else LANGUAGE_RECHECK_SECONDS
        if status.get("voice") == "on" and age(state.get("languages_at")) > recheck:
            changed = self._recheck_languages(state) or changed
        addons = dict(state.get("addons") or {})
        for slug in SLUGS:
            try:
                addons[slug] = str(self.manager.supervisor.addon_info(slug).get("state") or "unknown")
            except Exception:  # noqa: BLE001
                try:
                    if self.manager.supervisor.store_addon(slug).get("installed") is False:
                        addons[slug] = "missing"
                except Exception:  # noqa: BLE001 - unknown; keep what was seen
                    pass
        if addons != state.get("addons"):
            state["addons"], changed = addons, True
        if changed:
            self.save(state)
        return False
