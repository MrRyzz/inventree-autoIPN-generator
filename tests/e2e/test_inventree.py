"""End-to-end checks against a running InvenTree with the plugin active.

Run against the dev stack in ``dev/``:

    AUTOIPN_E2E_URL=http://localhost:8090 AUTOIPN_E2E_TOKEN=<api token> pytest tests/e2e

Skipped when the variables are not set. Never point this at a production server:
it creates categories and parts.
"""

from __future__ import annotations

import json
import os
import random
import string
import urllib.error
import urllib.request

import pytest

URL = os.environ.get("AUTOIPN_E2E_URL")
TOKEN = os.environ.get("AUTOIPN_E2E_TOKEN")

pytestmark = pytest.mark.skipif(not (URL and TOKEN), reason="AUTOIPN_E2E_URL / AUTOIPN_E2E_TOKEN not set")


def call(method: str, path: str, body=None):
    request = urllib.request.Request(
        URL.rstrip("/") + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Token {TOKEN}", "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read() or b"null")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"null")


CREATED = {"parts": [], "categories": []}


@pytest.fixture(scope="session", autouse=True)
def remove_created_records():
    """Delete what the tests made, so the dev instance stays tidy."""
    yield
    for pk in CREATED["parts"]:
        call("PATCH", f"/api/part/{pk}/", {"active": False})
        call("DELETE", f"/api/part/{pk}/")
    for pk in reversed(CREATED["categories"]):
        call("DELETE", f"/api/part/category/{pk}/", {"delete_parts": True, "delete_child_categories": True})


def unique(n=5) -> str:
    return "".join(random.choices(string.ascii_uppercase, k=n))


def make_category(parent=None, prefix=None, pattern=None, name=None) -> int:
    status, data = call("POST", "/api/part/category/", {"name": name or f"e2e {unique()}", "parent": parent})
    assert status == 201, data
    CREATED["categories"].append(data["pk"])
    if prefix or pattern:
        status, rule = call("POST", f"/plugin/autoipn/category/{data['pk']}/", {"prefix": prefix, "pattern": pattern})
        assert status == 200, rule
    return data["pk"]


def make_part(category, **fields) -> dict:
    status, data = call("POST", "/api/part/", {"name": f"e2e part {unique(8)}", "category": category, **fields})
    assert status == 201, data
    CREATED["parts"].append(data["pk"])
    return data


def test_new_part_gets_an_ipn_from_its_category_prefix():
    prefix = unique()
    category = make_category(prefix=prefix, pattern="{prefix}-{seq:4}")

    first = make_part(category)
    second = make_part(category)

    assert (first["IPN"], second["IPN"]) == (f"{prefix}-0001", f"{prefix}-0002")


def test_subcategory_without_prefix_uses_the_parent_prefix():
    prefix = unique()
    parent = make_category(prefix=prefix, pattern="{prefix}-{seq:3}")
    child = make_category(parent=parent)

    assert make_part(child)["IPN"] == f"{prefix}-001"


def test_category_without_prefix_leaves_ipn_empty():
    assert not make_part(make_category())["IPN"]


def test_ipn_typed_by_the_user_is_kept():
    category = make_category(prefix=unique())
    typed = f"HAND-{unique()}"

    assert make_part(category, IPN=typed)["IPN"] == typed


def test_bulk_assign_fills_parts_created_before_the_category_had_a_prefix():
    category = make_category()
    part = make_part(category)
    assert not part["IPN"]

    prefix = unique()
    call("POST", f"/plugin/autoipn/category/{category}/", {"prefix": prefix, "pattern": "{prefix}-{seq:2}"})
    status, preview = call("GET", f"/plugin/autoipn/bulk/preview/?category={category}")
    assert (status, preview["assignable"]) == (200, 1)

    status, result = call("POST", f"/plugin/autoipn/bulk/assign/?category={category}")
    assert (status, result["assigned"]) == (200, 1)
    assert call("GET", f"/api/part/{part['pk']}/")[1]["IPN"] == f"{prefix}-01"


def test_prefix_used_by_another_category_is_refused():
    prefix = unique()
    make_category(prefix=prefix)
    other = make_category()

    status, errors = call("POST", f"/plugin/autoipn/category/{other}/", {"prefix": prefix})

    assert status == 400 and "already used" in errors["prefix"]


def test_single_part_saved_before_its_prefix_can_be_assigned_from_the_part_page():
    category = make_category()
    part = make_part(category)
    prefix = unique()
    call("POST", f"/plugin/autoipn/category/{category}/", {"prefix": prefix, "pattern": "{prefix}-{seq:3}"})

    status, result = call("POST", f"/plugin/autoipn/part/{part['pk']}/assign/")

    assert (status, result["ipn"]) == (200, f"{prefix}-001")


def test_import_matches_category_names_containing_a_slash_ignoring_case():
    top = f"e2e {unique()}"
    parent = make_category(name=top)
    child = make_category(parent=parent, name=f"AC/DC {unique()} Adapters")
    child_name = call("GET", f"/api/part/category/{child}/")[1]["name"]
    prefix = unique()

    status, result = call("POST", "/plugin/autoipn/import/?apply=1", {f"{top.upper()}|{child_name.lower()}": prefix})

    assert (status, result["matched"], result["unknown_paths"]) == (200, 1, [])
    assert call("GET", f"/plugin/autoipn/category/{child}/")[1]["prefix"] == prefix


def test_import_reports_a_prefix_another_category_already_uses_and_skips_it():
    prefix = unique()
    make_category(prefix=prefix)
    top = f"e2e {unique()}"
    other = make_category(name=top)

    status, result = call("POST", "/plugin/autoipn/import/?apply=1", {top: prefix})

    assert (status, result["matched"]) == (200, 0)
    assert result["conflicts"] == [{"path": top, "prefix": prefix}]
    assert call("GET", f"/plugin/autoipn/category/{other}/")[1]["prefix"] is None


def test_ipn_that_part_ipn_regex_would_refuse_gives_a_clear_error():
    prefix = unique()
    category = make_category(prefix=prefix, pattern="{prefix}-{seq:4}")
    call("PATCH", "/api/settings/global/PART_IPN_REGEX/", {"value": "^[0-9]+$"})
    try:
        status, preview = call("POST", "/plugin/autoipn/preview/", {"pattern": "{prefix}-{seq:4}", "prefixes": [prefix]})
        assert "PART_IPN_REGEX" in preview["regex_problem"]

        status, data = call("POST", "/api/part/", {"name": f"e2e part {unique(8)}", "category": category})
        if status == 201:
            CREATED["parts"].append(data["pk"])
        assert status == 400
        assert "PART_IPN_REGEX" in json.dumps(data)
    finally:
        call("PATCH", "/api/settings/global/PART_IPN_REGEX/", {"value": ""})
