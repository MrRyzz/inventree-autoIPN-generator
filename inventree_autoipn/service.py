"""Glue between the pure pattern engine and InvenTree's database."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db.models import Q

from .pattern import IPNPattern, IPNSpaceExhausted, PatternError
from .rules import CategoryRule, Plan, Settings, regex_problem, resolve

METADATA_KEY = "autoipn"
NO_IPN = Q(IPN__isnull=True) | Q(IPN="")


def read_rule(category) -> CategoryRule:
    data = category.get_metadata(METADATA_KEY) or {}
    return CategoryRule(prefix=data.get("prefix") or None, pattern=data.get("pattern") or None)


def write_rule(category, prefix: str | None, pattern: str | None) -> None:
    data = {}
    if prefix:
        data["prefix"] = prefix
    if pattern:
        data["pattern"] = pattern
    category.set_metadata(METADATA_KEY, data)


def chain_for(category) -> list[CategoryRule]:
    """Rules from ``category`` up to the root (empty when there is no category)."""
    if category is None:
        return []
    ancestors = category.get_ancestors(include_self=True, ascending=True)
    return [read_rule(c) for c in ancestors]


def plan_for(category, settings: Settings) -> Plan:
    return resolve(chain_for(category), settings)


def existing_ipns(stem: str, exclude_pk=None) -> list[str]:
    from part.models import Part

    query = Part.objects.exclude(NO_IPN)
    if stem:
        query = query.filter(IPN__istartswith=stem)
    if exclude_pk:
        query = query.exclude(pk=exclude_pk)
    return list(query.values_list("IPN", flat=True))


def next_ipn(plan: Plan, settings: Settings, exclude_pk=None, taken=()) -> str:
    """Raise IPNSpaceExhausted or PatternError when no IPN can be made."""
    pattern = IPNPattern.parse(plan.pattern)
    stem = pattern.stem(plan.prefix, settings.seq_scope)
    existing = existing_ipns(stem, exclude_pk) + list(taken)
    return pattern.generate(plan.prefix, existing, seq_scope=settings.seq_scope)


def ipn_regex() -> str:
    """InvenTree's PART_IPN_REGEX setting; every IPN must match it to be saved."""
    from common.settings import get_global_setting

    return get_global_setting("PART_IPN_REGEX", "", create=False) or ""


def assign_ipn(part, settings: Settings) -> None:
    """Fill ``part.IPN`` in place if it is empty and a rule applies."""
    if part.IPN:
        return
    plan = plan_for(part.category, settings)
    if plan.pattern is None:
        return
    try:
        ipn = next_ipn(plan, settings, exclude_pk=part.pk)
    except (IPNSpaceExhausted, PatternError) as exc:
        raise ValidationError(str(exc)) from exc
    problem = regex_problem(ipn, ipn_regex())
    if problem:
        raise ValidationError(problem)
    part.IPN = ipn


@dataclass
class CategoryRow:
    id: int
    name: str
    pathstring: str
    level: int
    parent: int | None
    prefix: str | None
    pattern: str | None
    effective_prefix: str | None
    effective_pattern: str | None
    prefix_inherited: bool
    example: str | None
    note: str | None
    missing: int


def category_rows(settings: Settings) -> list[CategoryRow]:
    """Every category in tree order, with what it would assign next."""
    from part.models import Part, PartCategory

    missing = Counter(
        Part.objects.filter(NO_IPN).values_list("category", flat=True)
    )
    categories = list(PartCategory.objects.all().order_by("tree_id", "lft"))
    by_id = {c.pk: c for c in categories}
    regex = ipn_regex()

    rows = []
    for category in categories:
        chain, node = [], category
        while node is not None:
            chain.append(read_rule(node))
            node = by_id.get(node.parent_id)
        own = chain[0]
        plan = resolve(chain, settings)
        example, note = None, plan.skip_reason
        if plan.pattern:
            try:
                example = next_ipn(plan, settings)
            except (IPNSpaceExhausted, PatternError) as exc:
                note = str(exc)
            else:
                note = regex_problem(example, regex)
        rows.append(
            CategoryRow(
                id=category.pk,
                name=category.name,
                pathstring=category.pathstring,
                level=category.level,
                parent=category.parent_id,
                prefix=own.prefix,
                pattern=own.pattern,
                effective_prefix=plan.prefix,
                effective_pattern=plan.pattern,
                prefix_inherited=plan.prefix_inherited,
                example=example,
                note=note,
                missing=missing.get(category.pk, 0),
            )
        )
    return rows


def parts_without_ipn(category=None):
    """Parts with no IPN, optionally limited to ``category`` and its subcategories."""
    from part.models import Part

    query = Part.objects.filter(NO_IPN)
    if category is not None:
        query = query.filter(category__in=category.get_descendants(include_self=True))
    return query.select_related("category")
