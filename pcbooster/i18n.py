"""Translations. tr("English text", name=value) returns the text in the chosen language.

The English text is the key. fr.json / ar.json in data/i18n map English -> translation.
A missing key falls back to English (tests/test_i18n.py checks none are missing).
"""
from __future__ import annotations

import json
from pathlib import Path

LANGS = {"en": "English", "fr": "Français", "ar": "العربية"}
_DIR = Path(__file__).resolve().parent / "data" / "i18n"
_lang = "en"
_table: dict[str, str] = {}

LRI, PDI = "⁦", "⁩"   # Unicode isolates: keep paths and file names left-to-right inside Arabic text


def system_language() -> str:
    try:
        from PySide6.QtCore import QLocale
        code = QLocale.system().name()[:2]
    except Exception:  # noqa: BLE001
        code = "en"
    return code if code in LANGS else "en"


def init(setting: str = "auto") -> str:
    global _lang, _table
    _lang = setting if setting in LANGS else system_language()
    _table = {}
    if _lang != "en":
        try:
            _table = json.loads((_DIR / f"{_lang}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _table = {}
    return _lang


def lang() -> str:
    return _lang


def is_rtl() -> bool:
    return _lang == "ar"


def tr(text: str, **kw) -> str:
    s = _table.get(text) or text
    return s.format(**kw) if kw else s


def ltr(s: str) -> str:
    """Keep a path, command or exe name left-to-right when shown in Arabic."""
    return f"{LRI}{s}{PDI}" if _lang == "ar" and s else s
