"""Which pattern and prefix a category uses (pure Python)."""

from inventree_autoipn.rules import CategoryRule, Settings, resolve

DEFAULTS = Settings(default_pattern="{prefix}-{rand:4}")


def test_subcategory_without_a_prefix_inherits_the_nearest_parent_prefix():
    chain = [CategoryRule(), CategoryRule(), CategoryRule(prefix="ELE")]

    plan = resolve(chain, DEFAULTS)

    assert (plan.prefix, plan.pattern, plan.prefix_inherited) == ("ELE", "{prefix}-{rand:4}", True)


def test_custom_pattern_on_a_parent_applies_to_its_subcategories():
    chain = [CategoryRule(prefix="CER"), CategoryRule(prefix="CAP", pattern="{prefix}-{seq:5}")]

    plan = resolve(chain, DEFAULTS)

    assert (plan.prefix, plan.pattern, plan.prefix_inherited) == ("CER", "{prefix}-{seq:5}", False)


def test_category_without_any_prefix_is_skipped_with_a_reason_by_default():
    plan = resolve([CategoryRule(), CategoryRule()], DEFAULTS)

    assert plan.pattern is None
    assert "no IPN prefix" in plan.skip_reason


def test_category_without_any_prefix_can_use_the_fallback_pattern():
    settings = Settings(default_pattern="{prefix}-{rand:4}", fallback_pattern="PRT-{seq:5}")

    plan = resolve([CategoryRule()], settings)

    assert (plan.prefix, plan.pattern, plan.skip_reason) == (None, "PRT-{seq:5}", None)


def test_pattern_without_prefix_token_works_in_a_category_without_prefix():
    plan = resolve([CategoryRule(pattern="TOOL-{seq:3}")], DEFAULTS)

    assert (plan.pattern, plan.skip_reason) == ("TOOL-{seq:3}", None)


def test_part_without_a_category_follows_the_no_prefix_rule():
    assert resolve([], DEFAULTS).skip_reason is not None
