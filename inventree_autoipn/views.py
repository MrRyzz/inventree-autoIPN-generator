"""API used by the settings page, the category panel and the bulk dialog."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict

from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from . import service
from .pattern import IPNPattern, IPNSpaceExhausted, PatternError
from .rules import regex_problem
from .prefix_map import PrefixMapError, category_paths, export_prefix_map, read_prefix_map
from .suggest import suggest_prefixes

PREVIEW_PREFIXES = ["RES", "CAP", "MEC"]


class _PluginView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    plugin = None  # set in setup_urls

    def rule_settings(self):
        return self.plugin.rule_settings()

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.IsAuthenticated()]
        return [permissions.IsAdminUser()]


def _category(pk):
    from part.models import PartCategory

    return PartCategory.objects.get(pk=pk)


def _used_prefixes(exclude_pk=None) -> dict[str, int]:
    from part.models import PartCategory

    used = {}
    for category in PartCategory.objects.exclude(metadata__isnull=True):
        if category.pk == exclude_pk:
            continue
        prefix = service.read_rule(category).prefix
        if prefix:
            used[prefix.upper()] = category.pk
    return used


def _interface_flags() -> dict:
    from common.settings import get_global_setting

    return {
        "interface": bool(get_global_setting("ENABLE_PLUGINS_INTERFACE")),
        "urls": bool(get_global_setting("ENABLE_PLUGINS_URL")),
    }


class OverviewView(_PluginView):
    """Settings summary and the category table."""

    def get(self, request):
        rules = self.rule_settings()
        return Response({
            "settings": {key: self.plugin.get_setting(key) for key in self.plugin.SETTINGS},
            "flags": _interface_flags(),
            "categories": [asdict(row) for row in service.category_rows(rules)],
        })


class PreviewView(_PluginView):
    """Validate a pattern and show what it produces, without saving."""

    def get_permissions(self):
        return [permissions.IsAuthenticated()]

    def post(self, request):
        text = request.data.get("pattern", "")
        rules = self.rule_settings()
        try:
            pattern = IPNPattern.parse(text)
        except PatternError as exc:
            return Response({"valid": False, "error": str(exc)})

        prefixes = request.data.get("prefixes") or (PREVIEW_PREFIXES if pattern.uses_prefix else [None])
        examples, problem, regex = [], None, service.ipn_regex()
        for prefix in prefixes[:3]:
            try:
                existing = service.existing_ipns(pattern.stem(prefix, rules.seq_scope))
                example = pattern.generate(prefix, existing, seq_scope=rules.seq_scope)
            except (IPNSpaceExhausted, PatternError) as exc:
                examples.append(str(exc))
                continue
            examples.append(example)
            problem = problem or regex_problem(example, regex)
        return Response({
            "valid": True,
            "uses_prefix": pattern.uses_prefix,
            "examples": examples,
            "regex_problem": problem,
        })


class CategoryRuleView(_PluginView):
    """Read or change one category's prefix and custom pattern."""

    def get(self, request, pk):
        category = _category(pk)
        rules = self.rule_settings()
        rule = service.read_rule(category)
        plan = service.plan_for(category, rules)
        example, note = None, plan.skip_reason
        if plan.pattern:
            try:
                example = service.next_ipn(plan, rules)
            except (IPNSpaceExhausted, PatternError) as exc:
                note = str(exc)
        sharing = [
            c.pk
            for c in category.get_descendants()
            if service.plan_for(c, rules).prefix == plan.prefix and not service.read_rule(c).prefix
        ]
        return Response({
            "id": category.pk,
            "name": category.name,
            "prefix": rule.prefix,
            "pattern": rule.pattern,
            "effective_prefix": plan.prefix,
            "effective_pattern": plan.pattern,
            "prefix_inherited": plan.prefix_inherited,
            "default_pattern": rules.default_pattern,
            "example": example,
            "note": note,
            "subcategories_sharing_prefix": len(sharing) if rule.prefix else 0,
            "missing": service.parts_without_ipn(category).count(),
            "flags": _interface_flags(),
        })

    def post(self, request, pk):
        category = _category(pk)
        prefix = (request.data.get("prefix") or "").strip() or None
        pattern = (request.data.get("pattern") or "").strip() or None
        errors = {}
        if prefix and prefix.upper() in _used_prefixes(exclude_pk=category.pk):
            errors["prefix"] = f"Prefix {prefix} is already used by another category."
        if prefix and any(ch in prefix for ch in "{}"):
            errors["prefix"] = "A prefix cannot contain { or }."
        if pattern:
            try:
                IPNPattern.parse(pattern)
            except PatternError as exc:
                errors["pattern"] = str(exc)
        if errors:
            return Response(errors, status=400)
        service.write_rule(category, prefix, pattern)
        return self.get(request, pk)


class SuggestView(_PluginView):
    """Suggest prefixes for categories that have none. Nothing is saved."""

    def post(self, request):
        from part.models import PartCategory

        without = [
            (c.pk, c.name)
            for c in PartCategory.objects.all().order_by("tree_id", "lft")
            if not service.read_rule(c).prefix
        ]
        suggestions = suggest_prefixes(without, used=set(_used_prefixes()))
        return Response([asdict(s) for s in suggestions])


class ApplyPrefixesView(_PluginView):
    """Save several prefixes at once: {"prefixes": {"<category id>": "PFX"}}."""

    def post(self, request):
        prefixes = {int(k): v.strip() for k, v in (request.data.get("prefixes") or {}).items() if v and v.strip()}
        used = _used_prefixes()
        seen, errors = set(), {}
        for pk, prefix in prefixes.items():
            owner = used.get(prefix.upper())
            if (owner and owner != pk) or prefix.upper() in seen:
                errors[pk] = f"Prefix {prefix} is already used."
            seen.add(prefix.upper())
        if errors:
            return Response({"errors": errors}, status=400)
        with transaction.atomic():
            for pk, prefix in prefixes.items():
                category = _category(pk)
                service.write_rule(category, prefix, service.read_rule(category).pattern)
        return Response({"saved": len(prefixes)})


def _paths() -> dict[tuple[str, ...], int]:
    from part.models import PartCategory

    return category_paths(PartCategory.objects.values_list("pk", "name", "parent_id"))


class ExportView(_PluginView):
    def get(self, request):
        from part.models import PartCategory

        prefixes = {c.pk: service.read_rule(c).prefix for c in PartCategory.objects.all()}
        rows = [(path, prefixes.get(pk)) for path, pk in _paths().items()]
        return Response(export_prefix_map(sorted(rows)))


class ImportView(_PluginView):
    """Body: the prefix map itself. ?apply=1 saves, otherwise only reports."""

    def post(self, request):
        current = {pk: prefix for prefix, pk in _used_prefixes().items()}
        try:
            result = read_prefix_map(request.data, _paths(), current=current)
        except PrefixMapError as exc:
            return Response({"error": str(exc)}, status=400)
        if request.query_params.get("apply"):
            with transaction.atomic():
                for pk, prefix in result.prefixes.items():
                    category = _category(pk)
                    service.write_rule(category, prefix, service.read_rule(category).pattern)
        return Response({
            "matched": len(result.prefixes),
            "unknown_paths": result.unknown_paths,
            "conflicts": [asdict(c) for c in result.conflicts],
            "applied": bool(request.query_params.get("apply")),
        })


def _bulk_scope(request):
    pk = request.query_params.get("category")
    return _category(pk) if pk else None


class BulkPreviewView(_PluginView):
    """How many parts without IPN each category has, and what they would get."""

    def get(self, request):
        rules = self.rule_settings()
        groups = defaultdict(int)
        categories = {}
        for part in service.parts_without_ipn(_bulk_scope(request)):
            groups[part.category_id] += 1
            categories[part.category_id] = part.category
        rows = []
        for pk, count in groups.items():
            category = categories[pk]
            plan = service.plan_for(category, rules)
            example, note = None, plan.skip_reason
            if plan.pattern:
                try:
                    example = service.next_ipn(plan, rules)
                except (IPNSpaceExhausted, PatternError) as exc:
                    note = str(exc)
            rows.append({
                "category": pk,
                "path": category.pathstring if category else None,
                "prefix": plan.prefix,
                "parts": count,
                "example": example,
                "skipped": example is None,
                "note": note,
            })
        rows.sort(key=lambda r: (r["path"] is None, r["path"] or ""))
        return Response({
            "total": sum(r["parts"] for r in rows),
            "assignable": sum(r["parts"] for r in rows if not r["skipped"]),
            "rows": rows,
        })


class BulkAssignView(_PluginView):
    """Assign IPNs to parts without one. Parts that already have an IPN are untouched."""

    def post(self, request):
        assigned, skipped, failed = 0, 0, []
        for part in service.parts_without_ipn(_bulk_scope(request)):
            try:
                # Saving runs the plugin's IPN hook, so the same rules apply.
                part.save()
            except ValidationError as exc:
                failed.append({"part": part.pk, "name": part.name, "error": "; ".join(exc.messages)})
                continue
            if part.IPN:
                assigned += 1
            else:
                skipped += 1
        return Response({"assigned": assigned, "skipped": skipped, "failed": failed})


class PartAssignView(_PluginView):
    """Assign an IPN to one part that has none."""

    def post(self, request, pk):
        from part.models import Part

        part = Part.objects.get(pk=pk)
        if part.IPN:
            return Response({"ipn": part.IPN, "assigned": False})
        try:
            part.save()
        except ValidationError as exc:
            return Response({"error": "; ".join(exc.messages)}, status=400)
        return Response({"ipn": part.IPN, "assigned": bool(part.IPN)})
