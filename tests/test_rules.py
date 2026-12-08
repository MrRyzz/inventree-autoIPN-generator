"""Which pattern and prefix a category uses (pure Python)."""

from inventree_autoipn.rules import CategoryRule, Settings, regex_problem, resolve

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


def test_categories_deeper_than_three_levels_get_the_prefix_of_their_third_level_parent():
    # A prefix table keyed "L1|L2|L3" only reaches three levels; deeper
    # categories must still get the L3 prefix, and L2 the L1 prefix.
    l1, l2, l3 = CategoryRule(prefix="ELE"), CategoryRule(), CategoryRule(prefix="RES")
    level5 = [CategoryRule(), CategoryRule(), l3, l2, l1]
    level2 = [l2, l1]

    assert resolve(level5, DEFAULTS).prefix == "RES"
    assert resolve(level2, DEFAULTS).prefix == "ELE"


def test_ipn_regex_check_follows_inventree_part_ipn_regex():
    # InvenTree uses re.search, so the regex may match anywhere unless anchored.
    assert regex_problem("RES-0001", "") is None
    assert regex_problem("RES-0001", "^[A-Z]{3}-[0-9]{4}$") is None
    assert regex_problem("RES-0001", "RES") is None
    assert "PART_IPN_REGEX" in regex_problem("RES-0001", "^[0-9]+$")
    assert regex_problem("RES-0001", "([") is None  # a broken regex is InvenTree's to report
