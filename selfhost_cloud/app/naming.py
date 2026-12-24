"""The names Home Assistant uses for Cloud/Link on the running Core.

Core 2026.12 renamed Home Assistant Cloud to Home Assistant Link; homes on an
older Core still see Cloud in Home Assistant's own screens, so this app's
texts must say the same. Texts mark the words that depend on it with %HA%
(Home Assistant's feature name), %LINK% (the short name) and %PRODUCT%
(Self-hosted Cloud/Link) and are filled once per send or render. The app
name Supervisor shows ("Self-hosted Link app") never changes.
"""

from __future__ import annotations

import re

RENAMED = (2026, 12)
PLACEHOLDER = re.compile(r"%(HA|LINK|PRODUCT)%")
# Core version unknown: the Link names, with Home Assistant's menu named both ways (en, ko, ja).
HA_BOTH = ("Home Assistant Link (called Home Assistant Cloud before 2026.12)",
           "Home Assistant Link(2026.12 전에는 Home Assistant Cloud)",
           "Home Assistant Link（2026.12より前はHome Assistant Cloud）")


def era_of(version) -> str | None:
    """'cloud' before Core 2026.12, 'link' from it on (betas and dev builds too), None when unknown."""
    match = re.match(r"(\d{4})\.(\d{1,2})(?!\d)", version) if isinstance(version, str) else None
    if not match:
        return None
    return "cloud" if (int(match[1]), int(match[2])) < RENAMED else "link"


LANGUAGES = ("en", "ko", "ja")


def language(code) -> str | None:
    """en, ko or ja for a Home Assistant language code; None when unknown."""
    if not isinstance(code, str) or not code:
        return None
    base = code.lower().replace("_", "-").split("-")[0]
    return base if base in LANGUAGES else "en"


def home_language(supervisor) -> str:
    """The language Home Assistant is set to; English when it does not say."""
    try:
        config = supervisor.core_config()
    except Exception:  # noqa: BLE001 - only the wording depends on it
        config = None
    return language(config.get("language") if isinstance(config, dict) else None) or "en"


def names(era: str | None, language: int = 0) -> dict[str, str]:
    """The words for the placeholders; language indexes (en, ko, ja)."""
    if era == "cloud":
        return {"HA": "Home Assistant Cloud", "LINK": "Cloud", "PRODUCT": "Self-hosted Cloud"}
    return {"HA": "Home Assistant Link" if era == "link" else HA_BOTH[language], "LINK": "Link",
            "PRODUCT": "Self-hosted Link"}


def fill(text: str, era: str | None, language: int = 0) -> str:
    words = names(era, language)
    return PLACEHOLDER.sub(lambda match: words[match[1]], text)


def named(texts, era: str | None) -> tuple[str, ...]:
    """(en, ko, ja) texts with the era's names."""
    return tuple(fill(text, era, language) for language, text in enumerate(texts))


def product(era: str | None) -> str:
    """Notification title: Self-hosted Cloud or Self-hosted Link."""
    return names(era)["PRODUCT"]
