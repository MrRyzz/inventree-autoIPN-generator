"""Read and write the prefix table as JSON: {"Parent|Child": "PFX"} (pure Python)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

SEPARATOR = "|"


class PrefixMapError(ValueError):
    """The uploaded file is not a prefix map."""


@dataclass
class Conflict:
    path: str
    prefix: str


@dataclass
class ImportResult:
    prefixes: dict[int, str] = field(default_factory=dict)
    unknown_paths: list[str] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)


def category_paths(rows) -> dict[tuple[str, ...], int]:
    """Path of names for each category, built from ``(id, name, parent_id)`` rows.

    Built from the tree rather than by splitting a path string, so a
    category name may contain any character, including "/".
    """
    by_id = {pk: (name, parent) for pk, name, parent in rows}
    paths = {}
    for pk in by_id:
        names, node = [], pk
        while node is not None and node in by_id:
            name, node = by_id[node]
            names.append(name)
        paths[tuple(reversed(names))] = pk
    return paths


def _path(key: str) -> tuple[str, ...]:
    levels = [level.strip() for level in key.split(SEPARATOR)]
    while levels and not levels[-1]:
        levels.pop()
    return tuple(levels)


def _fold(path: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(level.casefold() for level in path)


def read_prefix_map(data, categories: dict[tuple[str, ...], int], current=None) -> ImportResult:
    """Match each path in ``data`` to a category id from ``categories``.

    Paths match ignoring case. ``current`` maps category id to the prefix it
    has now. A prefix that would end up on two categories is reported as a
    conflict and not applied.
    """
    if not isinstance(data, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in data.items()
    ):
        raise PrefixMapError('Expected a JSON object like {"Parent|Child": "PFX"}.')

    folded = {_fold(path): pk for path, pk in categories.items()}
    result = ImportResult()
    matched: dict[int, tuple[str, str]] = {}
    for key, prefix in data.items():
        category_id = folded.get(_fold(_path(key)))
        if category_id is None:
            result.unknown_paths.append(key)
        elif prefix.strip():
            matched[category_id] = (key, prefix.strip())

    final = {pk: p for pk, p in (current or {}).items() if p}
    final.update({pk: prefix for pk, (_, prefix) in matched.items()})
    owners = defaultdict(set)
    for pk, prefix in final.items():
        owners[prefix.upper()].add(pk)

    for pk, (key, prefix) in matched.items():
        if len(owners[prefix.upper()]) > 1:
            result.conflicts.append(Conflict(path=key, prefix=prefix))
        else:
            result.prefixes[pk] = prefix
    return result


def export_prefix_map(rows) -> dict[str, str]:
    """``rows`` are (path tuple, prefix or None) pairs."""
    return {SEPARATOR.join(path): prefix for path, prefix in rows if prefix}
