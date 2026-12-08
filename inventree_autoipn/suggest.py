"""Suggest prefixes from category names (pure Python). Nothing is saved here."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

PREFIX_LENGTH = 3

# Letters that do not decompose to ASCII with NFKD.
_EXTRA = str.maketrans({"ı": "i", "İ": "I", "ß": "ss", "ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "ł": "l", "Ł": "L"})


@dataclass(frozen=True)
class Suggestion:
    category_id: int
    prefix: str
    conflict: bool


def _letters(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name.translate(_EXTRA))
    return "".join(ch for ch in plain if ch.isascii() and ch.isalnum()).upper()


def suggest_prefixes(categories: list[tuple[int, str]], used: set[str]) -> list[Suggestion]:
    """``categories`` are (id, name) pairs; ``used`` holds prefixes already set.

    A suggestion that clashes with ``used`` or with an earlier suggestion is
    marked as a conflict so the user can pick another one.
    """
    taken = set(used)
    result = []
    for category_id, name in categories:
        prefix = _letters(name)[:PREFIX_LENGTH]
        conflict = not prefix or prefix in taken
        taken.add(prefix)
        result.append(Suggestion(category_id, prefix, conflict))
    return result
