#!/usr/bin/env python3
"""Independent sanity checks on gtfs/ (referential integrity, times, geometry, fares)."""
import csv, json, math, sys
from collections import defaultdict
from pathlib import Path

G = Path(__file__).resolve().parent.parent / "gtfs"
T = lambda n: list(csv.DictReader(open(G / n, encoding="utf-8")))
errs = []
def check(c, msg):
    if not c: errs.append(msg)

stops = {s["stop_id"]: s for s in T("stops.txt")}
routes = {r["route_id"] for r in T("routes.txt")}
trips = {t["trip_id"]: t for t in T("trips.txt")}
st = defaultdict(list)
for r in T("stop_times.txt"): st[r["trip_id"]].append(r)
shapes = defaultdict(list)
for r in T("shapes.txt"): shapes[r["shape_id"]].append(r)
services = {c["service_id"] for c in T("calendar.txt")}

def sec(t): h, m, s = map(int, t.split(":")); return h * 3600 + m * 60 + s
def hav(a, b):
    R = 6371008.8; p1, p2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(b[1]-a[1])/2)**2
    return 2*R*math.asin(math.sqrt(h))

for s in stops.values():
    check(18.4 < float(s["stop_lat"]) < 18.7 and 73.6 < float(s["stop_lon"]) < 74.0, f"stop out of area {s['stop_id']}")
    if s["parent_station"]: check(s["parent_station"] in stops, f"bad parent {s['stop_id']}")
for t in trips.values():
    check(t["route_id"] in routes and t["service_id"] in services and t["shape_id"] in shapes, f"trip ref {t['trip_id']}")
for tid, rows in st.items():
    check(tid in trips, f"stop_times orphan {tid}")
    rows.sort(key=lambda r: int(r["stop_sequence"]))
    times = [sec(r["departure_time"]) for r in rows]
    check(times == sorted(times) and len(set(times)) == len(times), f"times not strictly increasing {tid}")
    check(all(r["stop_id"] in stops for r in rows), f"bad stop in {tid}")
    d = [float(r["shape_dist_traveled"]) for r in rows]
    check(d == sorted(d), f"shape_dist not monotonic {tid}")
check(set(trips) <= set(st), "trips without stop_times")

# stops lie on their shape
for tid in [t for t in trips if t.endswith("_060000")]:
    sh = shapes[trips[tid]["shape_id"]]
    pts = [(float(p["shape_pt_lat"]), float(p["shape_pt_lon"])) for p in sh]
    worst = max(min(hav((float(stops[r["stop_id"]]["stop_lat"]), float(stops[r["stop_id"]]["stop_lon"])), p) for p in pts) for r in st[tid])
    print(f"{tid}: {len(st[tid])} stops, run {sec(st[tid][-1]['arrival_time'])-sec(st[tid][0]['departure_time'])} s, farthest stop from a shape vertex {worst:.0f} m")

# service span + headways
by = defaultdict(list)
for t in trips.values(): by[(t["route_id"], t["direction_id"])].append(sec(st[t["trip_id"]][0]["departure_time"]))
for k, v in sorted(by.items()):
    v.sort(); hw = sorted({b - a for a, b in zip(v, v[1:])})
    f = lambda x: f"{x//3600:02d}:{x%3600//60:02d}:{x%60:02d}"
    print(f"{k}: {len(v)} trips {f(v[0])} .. {f(v[-1])} headways(s)={hw}")

# fares
zone = {s["stop_id"]: s["zone_id"] for s in stops.values() if s["location_type"] == "0"}
fa = {f["fare_id"]: float(f["price"]) for f in T("fare_attributes.txt")}
rules = {(r["origin_id"], r["destination_id"]): fa[r["fare_id"]] for r in T("fare_rules.txt")}
check(len(rules) == len(T("fare_rules.txt")), "duplicate fare rules")
line = {r["route_id"]: set() for r in T("routes.txt")}
for rows in st.values(): pass
for tid in [t for t in trips if t.endswith("_060000") and "_0_" in t]:
    line[trips[tid]["route_id"]] = {r["stop_id"] for r in st[tid]}
pa = line["PURPLE"] | line["AQUA"]
missing = [(zone[a], zone[b]) for a in pa for b in pa if zone[a] != zone[b] and (zone[a], zone[b]) not in rules]
missing += [(zone[a], zone[b]) for a in line["PINK"] for b in line["PINK"] if zone[a] != zone[b] and (zone[a], zone[b]) not in rules]
check(not missing, f"missing fare pairs {missing[:5]}")
print("fare rules:", len(rules), "| min/max INR:", min(rules.values()), max(rules.values()),
      "| Purple/Aqua max", max(v for (a, b), v in rules.items() if a not in {zone[s] for s in line['PINK']} or b not in {zone[s] for s in line['PINK']}))
spot = {("MAN", "MBD"): 25, ("MDC", "HC2"): 12, ("PIM", "SGT"): 30, ("PIM", "RAW"): 35, ("VNZ", "RAW"): 30,
        ("MAN", "CVC"): 62, ("AUN", "BPL"): 12, ("AUN", "AGC"): 37, ("PIM", "STG"): 15, ("STG", "BHO"): 10}
for k, v in spot.items(): check(rules.get(k) == v, f"fare spot check {k}: {rules.get(k)} != {v}")

# Marathi translations
import re
tr = T("translations.txt")
dev = re.compile("[\u0900-\u097f]")
check(all(r["language"] == "mr" and dev.search(r["translation"]) for r in tr), "non-Devanagari Marathi text")
have = {r["record_id"] for r in tr if r["table_name"] == "stops" and r["field_name"] == "stop_name"}
check(have == set(stops), f"stops without Marathi name: {set(stops) - have}")
hs = {r["field_value"] for r in tr if r["field_name"] == "trip_headsign"}
check({t["trip_headsign"] for t in trips.values()} <= hs, "headsign without Marathi")
check({r["route_id"] for r in T("routes.txt")} <= {r["record_id"] for r in tr if r["table_name"] == "routes"}, "route without Marathi")
codes = {s["stop_id"]: s["stop_code"] for s in stops.values()}
coded = [s for s, c in codes.items() if c]
check(len(coded) == 30, f"expected 30 coded stops (27 stations + 2 District Court platforms + parent), got {len(coded)}")
check(all(c == "CVC" for s, c in codes.items() if s.startswith("CVC") and c), "District Court code")
check(not codes["MAN"] and not codes["CVC_PK"], "Pink stops must not carry invented codes (the Pink chart prints none)")
print("stop codes:", len(coded), "stops carry one (Pink has none)")
print("translations:", len(tr), "rows (mr)")
print("ERRORS:" if errs else "OK: no errors"); [print(" -", e) for e in errs[:30]]
sys.exit(1 if errs else 0)
