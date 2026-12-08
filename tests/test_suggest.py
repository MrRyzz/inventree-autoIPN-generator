"""Prefix suggestions for categories that have none (pure Python)."""

from inventree_autoipn.suggest import suggest_prefixes


def test_suggests_three_letters_and_flags_prefixes_already_taken():
    categories = [(5, "Screws"), (6, "Panels"), (7, "Panel Mounts"), (8, "Mechanical parts")]

    result = suggest_prefixes(categories, used={"MEC"})

    assert [(s.category_id, s.prefix, s.conflict) for s in result] == [
        (5, "SCR", False),
        (6, "PAN", False),
        (7, "PAN", True),
        (8, "MEC", True),
    ]


def test_non_ascii_names_become_plain_uppercase_letters():
    result = suggest_prefixes([(1, "Bağlantı elemanları"), (2, "Ölçü aletleri"), (3, "3D baskı")], used=set())

    assert [s.prefix for s in result] == ["BAG", "OLC", "3DB"]
