#!/usr/bin/env python3
"""Refresh the OSM extracts in data/osm/ (route geometry + station nodes).

Overpass instances are frequently at capacity, so several mirrors are tried.
Data (c) OpenStreetMap contributors, ODbL.
"""
import json, sys, time, urllib.parse, urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "osm"
MIRRORS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
QUERIES = {
    "routes.json": '[out:json][timeout:90];rel["route"~"subway|light_rail"]["network"~"Pune",i](18.3,73.6,18.8,74.1);out geom;',
    "stations.json": '[out:json][timeout:90];(node["railway"~"station|stop|halt"]["name"](18.45,73.65,18.65,73.95);'
                     'node["public_transport"~"station|stop_position"]["subway"="yes"](18.45,73.65,18.65,73.95);'
                     'node["station"="subway"](18.45,73.65,18.65,73.95););out body;',
}

def run(query):
    body = urllib.parse.urlencode({"data": query}).encode()
    for attempt in range(3):
        for url in MIRRORS:
            req = urllib.request.Request(url, body, {"User-Agent": "pune-metro-gtfs/0.1 (open data build script)"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    data = r.read()
                if data.lstrip().startswith(b"{"):
                    return data
            except Exception as e:  # noqa: BLE001
                print(f"  {url}: {e}", file=sys.stderr)
        time.sleep(15 * (attempt + 1))
    raise SystemExit("all Overpass mirrors failed")

OUT.mkdir(parents=True, exist_ok=True)
for name, q in QUERIES.items():
    print("fetching", name)
    (OUT / name).write_bytes(run(q))
