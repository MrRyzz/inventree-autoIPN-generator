"""Import and export of the prefix table as JSON (pure Python)."""

import pytest

from inventree_autoipn.prefix_map import PrefixMapError, export_prefix_map, read_prefix_map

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
