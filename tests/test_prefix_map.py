"""Import and export of the prefix table as JSON (pure Python)."""

import pytest

from inventree_autoipn.prefix_map import PrefixMapError, category_paths, export_prefix_map, read_prefix_map

CATEGORIES = {
    ("Electronics",): 1,
    ("Electronics", "Resistors"): 2,
    ("Mechanical", "Screws"): 3,
}


def test_import_matches_paths_and_reports_unknown_ones():
    data = {"Electronics": "ELE", "Electronics|Resistors|": "RES", "Optics|Lenses": "LEN"}

    result = read_prefix_map(data, CATEGORIES)

    assert result.prefixes == {1: "ELE", 2: "RES"}
    assert result.unknown_paths == ["Optics|Lenses"]


def test_import_rejects_anything_but_a_flat_text_map():
    with pytest.raises(PrefixMapError):
        read_prefix_map({"Electronics": {"prefix": "ELE"}}, CATEGORIES)
    with pytest.raises(PrefixMapError):
        read_prefix_map(["ELE"], CATEGORIES)


def test_export_writes_one_path_per_category_with_a_prefix():
    rows = [(("Electronics",), "ELE"), (("Electronics", "Resistors"), "RES"), (("Mechanical",), None)]

    assert export_prefix_map(rows) == {"Electronics": "ELE", "Electronics|Resistors": "RES"}


def test_paths_come_from_the_category_tree_so_names_may_contain_a_slash():
    rows = [(1, "Power", None), (2, "AC/DC Adapters", 1), (3, "PCB / Stencils", None)]

    paths = category_paths(rows)

    assert paths == {("Power",): 1, ("Power", "AC/DC Adapters"): 2, ("PCB / Stencils",): 3}
    result = read_prefix_map({"Power|AC/DC Adapters": "ACD", "PCB / Stencils": "STN"}, paths)
    assert result.prefixes == {2: "ACD", 3: "STN"}
    assert result.unknown_paths == []


def test_import_matches_paths_ignoring_case():
    result = read_prefix_map({"electronics|RESISTORS": "RES"}, CATEGORIES)

    assert result.prefixes == {2: "RES"}


def test_import_refuses_a_prefix_that_another_category_would_also_have():
    data = {"Electronics": "ELE", "Electronics|Resistors": "ele", "Mechanical|Screws": "MEC"}
    current = {4: "MEC"}  # a category outside the file already uses MEC

    result = read_prefix_map(data, CATEGORIES, current=current)

    assert result.prefixes == {}
    assert sorted(c.path for c in result.conflicts) == ["Electronics", "Electronics|Resistors", "Mechanical|Screws"]


def test_import_may_move_a_prefix_from_one_category_to_another():
    result = read_prefix_map({"Electronics": "RES", "Electronics|Resistors": "RS"}, CATEGORIES, current={1: "ELE", 2: "RES"})

    assert result.prefixes == {1: "RES", 2: "RS"}
    assert result.conflicts == []
