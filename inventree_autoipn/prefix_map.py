"""Read and write the prefix table as JSON: {"Parent|Child": "PFX"} (pure Python)."""

from __future__ import annotations

from dataclasses import dataclass, field

SEPARATOR = "|"


class PrefixMapError(ValueError):
    """The uploaded file is not a prefix map."""


@dataclass
class ImportResult:
    prefixes: dict[int, str] = field(default_factory=dict)
    unknown_paths: list[str] = field(default_factory=list)


def _path(key: str) -> tuple[str, ...]:
    levels = [level.strip() for level in key.split(SEPARATOR)]
    while levels and not levels[-1]:
        levels.pop()
    return tuple(levels)


def read_prefix_map(data, categories: dict[tuple[str, ...], int]) -> ImportResult:
    """Match each path in ``data`` to a category id from ``categories``."""
    if not isinstance(data, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in data.items()
    ):
        raise PrefixMapError('Expected a JSON object like {"Parent|Child": "PFX"}.')

    result = ImportResult()
    for key, prefix in data.items():
        category_id = categories.get(_path(key))
        if category_id is None:
            result.unknown_paths.append(key)
        elif prefix.strip():
            result.prefixes[category_id] = prefix.strip()
    return result


def export_prefix_map(rows) -> dict[str, str]:
    """``rows`` are (path tuple, prefix or None) pairs."""
    return {SEPARATOR.join(path): prefix for path, prefix in rows if prefix}
