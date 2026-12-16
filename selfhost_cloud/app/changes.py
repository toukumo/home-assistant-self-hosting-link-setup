"""What changed in each app version, in English, Korean and Japanese.

changes.json lists versions newest first; each has the same number of lines in
"en", "ko" and "ja". The texts may use the %HA%, %LINK% and %PRODUCT%
placeholders of naming.py. build_app.py refuses to build a version whose
changes are missing or untranslated, and writes CHANGELOG.md (shown by Home
Assistant's update window) from the same file.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

from naming import fill

LANGUAGES = ("en", "ko", "ja")
FILE = Path(__file__).with_name("changes.json")
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")
HEADING = {"en": "What's new in this version:", "ko": "이번 버전에서 바뀐 점:",
           "ja": "このバージョンの変更点:"}
LABEL = {"en": "English", "ko": "한국어", "ja": "日本語"}


def _key(version: str) -> tuple:
    match = VERSION.fullmatch(version)
    if not match:
        raise ValueError(f"not a version: {version!r}")
    return tuple(int(part) for part in match.groups())


def check(entries: list, current: str | None = None) -> None:
    """Raise ValueError with a plain reason when the list is not complete."""
    if not isinstance(entries, list) or not entries:
        raise ValueError("no versions")
    previous = None
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"version", *LANGUAGES}:
            raise ValueError(f"each version needs exactly: version, {', '.join(LANGUAGES)}")
        version = entry["version"]
        key = _key(version)
        if previous is not None and key >= previous:
            raise ValueError(f"{version} is out of order (newest first)")
        previous = key
        lines = [entry[language] for language in LANGUAGES]
        if any(not isinstance(texts, list) or not texts for texts in lines):
            raise ValueError(f"{version}: every language needs at least one line")
        if len({len(texts) for texts in lines}) != 1:
            raise ValueError(f"{version}: the languages have a different number of lines")
        for texts in lines:
            if any(not isinstance(text, str) or not text.strip() or "\n" in text for text in texts):
                raise ValueError(f"{version}: empty or multi-line text")
    if current is not None and entries[0]["version"] != current:
        raise ValueError(f"the newest entry is {entries[0]['version']}, but the app is {current}: "
                         f"add what changed in {current} in {', '.join(LANGUAGES)}")


def load(path: Path = FILE) -> list:
    entries = json.loads(Path(path).read_text(encoding="utf-8"))["versions"]
    check(entries)
    return entries


def entry(version: str, path: Path = FILE) -> dict | None:
    """One version's changes, or None (also when the file cannot be read)."""
    try:
        entries = load(path)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return next((item for item in entries if item["version"] == version), None)


def language(code) -> str | None:
    """en, ko or ja for a Home Assistant language code; None when unknown."""
    if not isinstance(code, str) or not code:
        return None
    base = code.lower().replace("_", "-").split("-")[0]
    return base if base in LANGUAGES else "en"


def lines(item: dict, lang: str, era: str | None) -> list:
    return [fill(text, era, LANGUAGES.index(lang)) for text in item[lang]]


def message(item: dict, lang: str | None, era: str | None) -> str:
    """Notification text: one language, or all three when it is unknown."""
    parts = []
    for code in ([lang] if lang else LANGUAGES):
        parts.append(HEADING[code] + "\n" + "\n".join("- " + text for text in lines(item, code, era)))
    return "\n\n".join(parts)


def page(item: dict | None) -> dict | None:
    """What the app page shows: the version and its lines per language (names filled in the page)."""
    if item is None:
        return None
    return {"version": item["version"], **{code: list(item[code]) for code in LANGUAGES}}


def markdown(entries: list, limit: int = 10) -> str:
    """CHANGELOG.md for Home Assistant's update window, all three languages per version."""
    out = ["# Changelog", ""]
    for item in entries[:limit]:
        out += [f"## {item['version']}", ""]
        for code in LANGUAGES:
            out += [f"**{LABEL[code]}**", ""]
            out += ["- " + text for text in lines(item, code, "link")]
            out.append("")
    return "\n".join(out)
