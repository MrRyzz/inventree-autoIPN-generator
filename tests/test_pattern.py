"""Behaviour of the IPN pattern engine (pure Python, no InvenTree needed)."""

import re

import pytest

from inventree_autoipn.pattern import IPNPattern, IPNSpaceExhausted, PatternError


def test_first_sequential_ipn_starts_at_one():
    pattern = IPNPattern.parse("{prefix}-{seq:4}")

    assert pattern.generate(prefix="RES", existing=[]) == "RES-0001"


def test_sequence_continues_after_highest_matching_ipn():
    pattern = IPNPattern.parse("{prefix}-{seq:4}")
    existing = ["RES-0009", "RES-0010", "RES-0002", "CAP-0500", "RES-X", "RES-00011"]

    # 0010 is the highest RES number (numeric, not text order); CAP-0500 is
    # another prefix and RES-00011 does not fit the 4-digit pattern.
    assert pattern.generate(prefix="RES", existing=existing) == "RES-0011"


class FixedRandom:
    """Stand-in for random.Random that returns scripted numbers."""

    def __init__(self, *numbers):
        self._numbers = list(numbers)

    def randrange(self, stop):
        return self._numbers.pop(0)


def test_random_ipn_retries_until_it_finds_an_unused_number():
    pattern = IPNPattern.parse("{prefix}-{rand:4}")
    existing = ["CAP-0042", "CAP-0007"]

    ipn = pattern.generate(prefix="CAP", existing=existing, rng=FixedRandom(42, 7, 1234))

    assert ipn == "CAP-1234"


class AlwaysRandom:
    def __init__(self, number):
        self._number = number

    def randrange(self, stop):
        return self._number


def test_random_ipn_still_finds_the_last_free_number_when_guesses_keep_colliding():
    pattern = IPNPattern.parse("X-{rand:1}")
    existing = [f"X-{n}" for n in range(10) if n != 5]

    assert pattern.generate(prefix=None, existing=existing, rng=AlwaysRandom(3)) == "X-5"


def test_full_random_space_raises_a_clear_error():
    pattern = IPNPattern.parse("{prefix}-{rand:1}")
    existing = [f"CAP-{n}" for n in range(10)]

    with pytest.raises(IPNSpaceExhausted, match="CAP"):
        pattern.generate(prefix="CAP", existing=existing)


def test_sequence_past_its_width_raises_a_clear_error():
    pattern = IPNPattern.parse("{prefix}-{seq:2}")

    with pytest.raises(IPNSpaceExhausted, match="RES"):
        pattern.generate(prefix="RES", existing=["RES-99"])


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{prefix}-{serial:4}", "Unknown token {serial:4}"),
        ("{prefix}-{seq}", "{seq} needs a width"),
        ("{prefix}-{rand:x}", "{rand:x} needs a width"),
        ("{prefix}-{seq:0}", "between 1 and 12"),
        ("{prefix}-{rand:13}", "between 1 and 12"),
        ("{prefix}-{seq:4", "Unclosed {"),
        ("{prefix}}-{seq:4}", "Unmatched }"),
        ("{seq:3}-{seq:3}", "only one {seq:N}"),
        ("{prefix}-", "needs {seq:N} or {rand:N}"),
        ("", "needs {seq:N} or {rand:N}"),
    ],
)
def test_invalid_patterns_are_rejected_with_a_readable_reason(text, message):
    with pytest.raises(PatternError, match=re.escape(message)):
        IPNPattern.parse(text)


def test_global_sequence_scope_counts_across_all_prefixes():
    pattern = IPNPattern.parse("{prefix}-{seq:4}")
    existing = ["RES-0003", "CAP-0007", "MEC-0001"]

    assert pattern.generate(prefix="RES", existing=existing, seq_scope="global") == "RES-0008"


def test_existing_ipns_are_compared_without_regard_to_case():
    # InvenTree rejects duplicate IPNs case-insensitively.
    pattern = IPNPattern.parse("{prefix}-{rand:1}")
    existing = [f"cap-{n}" for n in range(10) if n != 4]

    assert pattern.generate(prefix="CAP", existing=existing, rng=AlwaysRandom(0)) == "CAP-4"


def test_stem_is_the_fixed_text_before_the_first_number():
    assert IPNPattern.parse("{prefix}-{seq:4}").stem("RES") == "RES-"
    assert IPNPattern.parse("PRT-{rand:5}").stem(None) == "PRT-"
    assert IPNPattern.parse("{seq:4}-{prefix}").stem("RES") == ""
    assert IPNPattern.parse("{prefix}-{seq:4}").stem("RES", seq_scope="global") == ""
