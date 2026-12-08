"""Fill the local dev InvenTree with a small category tree and parts.

    python dev/seed_demo.py http://localhost:8090 <api token>

Only for the dev stack in this folder. It creates data; never run it against a real server.
"""

import json
import sys
import urllib.request

URL, TOKEN = sys.argv[1].rstrip("/"), sys.argv[2]


def call(method, path, body=None):
    request = urllib.request.Request(
        URL + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Token {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read() or b"null")


def category(name, parent=None, prefix=None, pattern=None):
    pk = call("POST", "/api/part/category/", {"name": name, "parent": parent})["pk"]
    if prefix or pattern:
        call("POST", f"/plugin/autoipn/category/{pk}/", {"prefix": prefix, "pattern": pattern})
    return pk


def parts(cat, *names):
    for name in names:
        call("POST", "/api/part/", {"name": name, "category": cat})


electronics = category("Electronics", prefix="ELE")
resistors = category("Resistors", electronics, prefix="RES")
capacitors = category("Capacitors", electronics, prefix="CAP", pattern="{prefix}-{seq:5}")
connectors = category("Connectors", electronics)
mechanical = category("Mechanical", prefix="MEC")
screws = category("Screws", mechanical)
panels = category("Panels", mechanical)
mounts = category("Panel Mounts", mechanical)
washers = category("Washers", mechanical)

parts(resistors, "10k 0603 1%", "4k7 0603 1%", "100R 0805 5%")
parts(capacitors, "100nF 0603 X7R", "10uF 0805 X5R")
parts(connectors, "JST PH 2-pin header")
parts(mechanical, "Rack rail 19in")

# Parts created before their category had a prefix: no IPN yet.
call("POST", f"/plugin/autoipn/category/{mechanical}/", {"prefix": ""})
parts(screws, "M3x8 DIN 912", "M3x12 DIN 912")
parts(washers, "M3 washer, stainless", "M4 washer, stainless")
call("POST", f"/plugin/autoipn/category/{mechanical}/", {"prefix": "MEC"})
print("Demo data created.")
