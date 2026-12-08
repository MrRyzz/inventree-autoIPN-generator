"""Decide which pattern and prefix apply to a category (pure Python)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .pattern import IPNPattern, PatternError

NO_PREFIX_REASON = "The category has no IPN prefix, and neither do its parents."


@dataclass(frozen=True)
class CategoryRule:
    """What a single category stores: its own prefix and custom pattern, if any."""

    prefix: str | None = None
    pattern: str | None = None


@dataclass(frozen=True)
class Settings:
    default_pattern: str
    # Used when no prefix is found and the pattern needs one. None: leave IPN empty.
    fallback_pattern: str | None = None
    seq_scope: str = "prefix"


@dataclass(frozen=True)
class Plan:
    prefix: str | None
    pattern: str | None
    prefix_inherited: bool = False
    skip_reason: str | None = None


def resolve(chain: list[CategoryRule], settings: Settings) -> Plan:
    """``chain`` runs from the part's category up to the root category.

    Prefix and custom pattern each come from the nearest category that sets one.
    """
    owner = next((i for i, rule in enumerate(chain) if rule.prefix), None)
    prefix = chain[owner].prefix if owner is not None else None
    pattern = next((rule.pattern for rule in chain if rule.pattern), settings.default_pattern)

    try:
        needs_prefix = IPNPattern.parse(pattern).uses_prefix
    except PatternError as exc:
        return Plan(prefix, None, skip_reason=str(exc))

    if needs_prefix and not prefix:
        if settings.fallback_pattern:
            return Plan(None, settings.fallback_pattern)
        return Plan(None, None, skip_reason=NO_PREFIX_REASON)

    return Plan(prefix, pattern, prefix_inherited=bool(owner))


def regex_problem(ipn: str, regex: str) -> str | None:
    """Explain why ``ipn`` would fail InvenTree's PART_IPN_REGEX setting, if it would."""
    regex = (regex or "").strip()
    if not regex:
        return None
    try:
        if re.search(regex, ipn):
            return None
    except re.error:
        return None
    return (
        f"The IPN {ipn} does not match the PART_IPN_REGEX setting ({regex}), "
        "so InvenTree would refuse it. Change the pattern or that setting."
    )
