"""AutoIPN plugin: fills in a part's IPN from a per-category pattern."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from plugin import InvenTreePlugin
from plugin.mixins import SettingsMixin, UrlsMixin, UserInterfaceMixin, ValidationMixin

from . import PLUGIN_VERSION, service
from .pattern import IPNPattern, PatternError
from .rules import Settings


def validate_pattern(value):
    if not value:
        return
    try:
        IPNPattern.parse(value)
    except PatternError as exc:
        raise ValidationError(str(exc)) from exc


class AutoIPNPlugin(SettingsMixin, ValidationMixin, UrlsMixin, UserInterfaceMixin, InvenTreePlugin):
    """Assigns an IPN when a part is saved, using a pattern per category."""

    TITLE = "AutoIPN Generator"
    NAME = "AutoIPN Generator"
    SLUG = "autoipn"
    DESCRIPTION = "Assigns an IPN when a part is saved, using a pattern per category."
    VERSION = PLUGIN_VERSION
    AUTHOR = "MrRyzz"
    WEBSITE = "https://github.com/MrRyzz/inventree-autoIPN-generator"
    LICENSE = "MIT"
    MIN_VERSION = "1.0.0"

    ADMIN_SOURCE = "Settings.js:renderPluginSettings"

    SETTINGS = {
        "DEFAULT_PATTERN": {
            "name": "Default pattern",
            "description": "Used by every category without a custom pattern. Tokens: {prefix}, {seq:N}, {rand:N}.",
            "default": "{prefix}-{seq:4}",
            "validator": validate_pattern,
        },
        "SEQ_SCOPE": {
            "name": "Sequence scope",
            "description": "{seq:N} counts separately for each prefix, or once for all parts.",
            "choices": [("prefix", "Per prefix"), ("global", "Global")],
            "default": "prefix",
        },
        "NO_PREFIX_MODE": {
            "name": "Category without a prefix",
            "description": "What to do when the pattern needs {prefix} and the category has none.",
            "choices": [("skip", "Leave IPN empty and warn"), ("fallback", "Use the fallback pattern")],
            "default": "skip",
        },
        "FALLBACK_PATTERN": {
            "name": "Fallback pattern",
            "description": "Pattern without {prefix}, used for categories without a prefix.",
            "default": "PRT-{seq:5}",
            "validator": validate_pattern,
        },
    }

    def rule_settings(self) -> Settings:
        fallback = None
        if self.get_setting("NO_PREFIX_MODE") == "fallback":
            fallback = self.get_setting("FALLBACK_PATTERN") or None
        return Settings(
            default_pattern=self.get_setting("DEFAULT_PATTERN") or "{prefix}-{seq:4}",
            fallback_pattern=fallback,
            seq_scope=self.get_setting("SEQ_SCOPE") or "prefix",
        )

    # ValidationMixin: runs inside Part.clean(), before the duplicate IPN check,
    # so the IPN is written in the same database save as the part.
    def validate_part_ipn(self, ipn, part, **kwargs):
        if not ipn:
            try:
                service.assign_ipn(part, self.rule_settings())
            except ValidationError as exc:
                raise ValidationError("; ".join(exc.messages)) from exc
        return None

    # UrlsMixin
    def setup_urls(self):
        from django.urls import path

        from . import views

        def bind(view):
            return type(view.__name__, (view,), {"plugin": self}).as_view()

        return [
            path("overview/", bind(views.OverviewView), name="overview"),
            path("preview/", bind(views.PreviewView), name="preview"),
            path("category/<int:pk>/", bind(views.CategoryRuleView), name="category"),
            path("suggest/", bind(views.SuggestView), name="suggest"),
            path("apply-prefixes/", bind(views.ApplyPrefixesView), name="apply-prefixes"),
            path("export/", bind(views.ExportView), name="export"),
            path("import/", bind(views.ImportView), name="import"),
            path("bulk/preview/", bind(views.BulkPreviewView), name="bulk-preview"),
            path("bulk/assign/", bind(views.BulkAssignView), name="bulk-assign"),
            path("part/<int:pk>/assign/", bind(views.PartAssignView), name="part-assign"),
        ]

    # UserInterfaceMixin
    def get_ui_panels(self, request, context: dict, **kwargs):
        model = context.get("target_model")
        pk = context.get("target_id")
        if not pk:
            return []

        if model == "partcategory":
            return [{
                "key": "autoipn-category",
                "title": "IPN",
                "description": "IPN prefix and pattern for this category",
                "icon": "ti:hash:outline",
                "source": self.plugin_static_file("Panel.js:renderCategoryPanel"),
            }]

        if model == "part":
            from part.models import Part

            part = Part.objects.filter(pk=pk).select_related("category").first()
            if part is None or part.IPN:
                return []
            plan = service.plan_for(part.category, self.rule_settings())
            return [{
                "key": "autoipn-part",
                "title": "IPN",
                "description": "Why this part has no IPN",
                "icon": "ti:alert-triangle:outline",
                "source": self.plugin_static_file("Panel.js:renderPartPanel"),
                "context": {
                    "part": part.pk,
                    "category": part.category_id,
                    "category_name": part.category.name if part.category else None,
                    "prefix": plan.prefix,
                    # True: a rule applies now, the part was saved before it existed.
                    "ready": plan.pattern is not None,
                    "reason": plan.skip_reason,
                },
            }]

        return []
