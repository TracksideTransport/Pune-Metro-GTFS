#!/usr/bin/env python3
"""Build the static Pune Metro GTFS feed into gtfs/ and pune-metro-gtfs.zip.

Inputs (all under data/):
  osm/routes.json, osm/stations.json   OSM extract (scripts/fetch_osm.py)
  fares_purple_aqua.csv                directional fare matrix, official chart
  timetable.json                       service bands, run times, Pink fare slabs
Standard library only.
"""
import csv, json, math, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / "data", ROOT / "gtfs"
TT = json.load(open(DATA / "timetable.json"))
OSM_ST = {e["id"]: e for e in json.load(open(DATA / "osm" / "stations.json"))["elements"]}
OSM_RT = {e["id"]: e for e in json.load(open(DATA / "osm" / "routes.json"))["elements"]}

# (stop_id, official English name, OSM node id(s)); order = direction_id 0
STATIONS = {
    "PURPLE": [
        ("PIM", "PCMC", [10214268972]), ("STG", "Sant Tukaram Nagar", [7944597690]),
        ("BHO", "Nashik Phata (Bhosari)", [7944597706]), ("KWA", "Kasarwadi", [7944597699]),
        ("PGD", "Phugewadi", [7944584963]), ("DDI", "Dapodi", [7944584975]),
        ("BPI", "Bopodi", [7944597711]), ("KHK", "Khadki", [13644302877]),
        ("SJO", "Shivaji Nagar", [11097510271]), ("CVC_PU", "District Court", [11097510274]),
        ("BPD", "Kasba Peth", [12211880200]), ("MNA", "Mahatma Phule Mandai", [7944597694]),
        ("SGT", "Swargate", [7944597710]),
    ],
    "AQUA": [
        ("VNZ", "Vanaz", [9599243853]), ("AND", "Anand Nagar", [9599243854]),
        ("ICY", "Paud Phata", [9599243855]), ("NST", "S.N.D.T. College", [9599243856]),
        ("GWC", "Garware College", [9599243857]), ("DGK", "Deccan Gymkhana", [11097527725]),
        ("SAN", "Chhatrapati Sambhaji Udyan", [11097527718]), ("PMC", "PMC", [7944584980]),
        ("CVC_AQ", "District Court", [7944597685]),
        ("MGA", "RTO Pune", [11097527715, 11097527716]),  # OSM name: Mangalwar Peth
        ("PRS", "Pune Railway Station", [11097527713, 11097527714]),
        ("RUC", "Ruby Hall Clinic", [7944584984]), ("BUN", "Bund Garden", [11699340649]),
        ("YER", "Yerwada", [11699340652]), ("KNA", "Kalyani Nagar", [11699340655]),
        ("RAW", "Ramwadi", [11699340657]),
    ],
    "PINK": [
        ("MAN", "Maan", [7944584973]), ("MDC", "Maan MIDC Circle (Phase II)", [7944597688]),
        ("MBD", "Maan Bus Depot", [7944584965]), ("HC2", "Hinjawadi Phase II Circle II", [7944584983]),
        ("HC1", "Hinjawadi Phase II Circle I", [7944597696]), ("PBC", "Padmabhushan Chowk", [14334230170]),
        ("SSM", "Shree Shiv Chhatrapati Shivaji Maharaj Chowk, Hinjawadi", [13647113374]),
        ("HP1", "Hinjawadi Phase I", [13647113373]), ("WKC", "Wakad Chowk", [7944597702]),
        ("SSC", "Shree Shiv Chhatrapati Sports Complex, Mahalunge", [7944584964]),
        ("MIT", "Mitcon Balewadi", [13647113369]), ("RKL", "R. K. Laxman Museum Balewadi", [14334230175]),
        ("BHS", "Balewadi High Street", [13647113368]), ("BPH", "Balewadi Phata", [13647113367]),
        ("BGN", "Baner Gaon", [13647113366]), ("BPL", "Baner Pashan Link Road", [13647113365]),
        ("AUN", "Aundh", [13647113364]), ("SKN", "Sakal Nagar", [13647113363]),
        ("SPP", "Savitribai Phule Pune University", [13647113362]),
        ("RBI", "Bhosalenagar - RBI", [7944597700]), ("AGC", "Agriculture College", [7944597695]),
        ("SJN", "Shivajinagar", [7944584959]), ("CVC_PK", "District Court", [13570390374]),
    ],
}
ROUTES = {  # id: (osm relation Maan->.. / PCMC->.. / Vanaz->.., short, long, colour, text)
    "PURPLE": (13917123, "Purple Line", "PCMC - Swargate", "7B2D8E", "FFFFFF"),
    "AQUA": (13916710, "Aqua Line", "Vanaz - Ramwadi", "00AEEF", "000000"),
    "PINK": (21872220, "Pink Line", "Maan - District Court", "F91C91", "FFFFFF"),
}
# Lines 1 and 2 are run by Maha-Metro; Line 3 by Pune IT City Metro Rail Limited (separate operator and site)
AGENCIES = {
    "MAHAMETRO": ("Pune Metro (Maha-Metro)", "https://www.punemetrorail.org", "022-45000800"),
    "PITCMRL": ("Pune Metro Line 3 (PITCMRL)", "https://punerimetro.in", ""),
}
AGENCY_OF = {"PURPLE": "MAHAMETRO", "AQUA": "MAHAMETRO", "PINK": "PITCMRL"}
# Station codes are printed on the Purple/Aqua fare chart (Pink chart prints none, so Pink stops get no code)
STOP_CODE = {sid: ("CVC" if sid in ("CVC_PU", "CVC_AQ") else sid)
             for line in ("PURPLE", "AQUA") for sid, *_ in STATIONS[line]}
DC_PARENT, DC_CHILDREN = "CVC", ("CVC_PU", "CVC_AQ", "CVC_PK")
SERVICE_ID = "DAILY"
FEED_START, FEED_END = "20261127", "20271126"

# ---------------------------------------------------------------- geometry
R = 6371008.8
LAT0 = math.radians(18.55)

def xy(lat, lon):
    return R * math.radians(lon) * math.cos(LAT0), R * math.radians(lat)

def hav(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

def stitch(rel_id):
    pts = []
    for m in OSM_RT[rel_id]["members"]:
        if m["type"] != "way" or m["role"] != "":
            continue
        g = [(p["lat"], p["lon"]) for p in m["geometry"]]
        if pts and hav(pts[-1], g[0]) > hav(pts[-1], g[-1]):
            g.reverse()
        pts += g[1:] if pts and hav(pts[-1], g[0]) < 1 else g
    clean = [pts[0]] + [p for i, p in enumerate(pts[1:]) if p != pts[i]]
    cum = [0.0]
    for a, b in zip(clean, clean[1:]):
        cum.append(cum[-1] + hav(a, b))
    return clean, cum

def project(pt, pts, cum):
    """Chainage (m) of the nearest point on the polyline."""
    px, py = xy(*pt)
    best = (1e18, 0.0)
    for i in range(len(pts) - 1):
        ax, ay = xy(*pts[i]); bx, by = xy(*pts[i + 1])
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
        d = math.hypot(px - (ax + t * dx), py - (ay + t * dy))
        if d < best[0]:
            best = (d, cum[i] + t * (cum[i + 1] - cum[i]))
    return best[1]

def node_pos(ids):
    es = [OSM_ST[i] for i in ids]
    return sum(e["lat"] for e in es) / len(es), sum(e["lon"] for e in es) / len(es)

# ---------------------------------------------------------------- stops / shapes
stops, stop_line, stop_pos = [], {}, {}
for line, lst in STATIONS.items():
    for sid, name, ids in lst:
        lat, lon = node_pos(ids)
        stop_pos[sid], stop_line[sid] = (lat, lon), line
        is_dc = sid in DC_CHILDREN
        stops.append({
            "stop_id": sid, "stop_code": STOP_CODE.get(sid, ""), "stop_name": name, "stop_lat": f"{lat:.6f}", "stop_lon": f"{lon:.6f}",
            "zone_id": DC_PARENT if is_dc else sid, "location_type": 0,
            "parent_station": DC_PARENT if is_dc else "",
            "stop_desc": (f"{line.title()} Line platforms" if is_dc
                          else "Also signed Mangalwar Peth" if sid == "MGA" else ""),
        })
dcl = [stop_pos[c] for c in DC_CHILDREN]
stops.insert(0, {"stop_id": DC_PARENT, "stop_code": "CVC", "stop_name": "District Court", "stop_lat": f"{sum(p[0] for p in dcl)/3:.6f}",
                 "stop_lon": f"{sum(p[1] for p in dcl)/3:.6f}", "zone_id": "", "location_type": 1,
                 "parent_station": "", "stop_desc": "Interchange: Purple, Aqua and Pink lines"})

shapes, chain, shape_len = {}, {}, {}
for line, (rel, *_rest) in ROUTES.items():
    pts, cum = stitch(rel)
    shapes[line] = (pts, cum)
    shape_len[line] = cum[-1]
    chain[line] = []
    for sid, _n, _ids in STATIONS[line]:
        chain[line].append(project(stop_pos[sid], pts, cum))
    assert chain[line] == sorted(chain[line]), f"{line}: stations not monotonic along shape"

# ---------------------------------------------------------------- fares
def read_matrix():
    rows = list(csv.reader(open(DATA / "fares_purple_aqua.csv")))
    cols = rows[0][1:]
    return {r[0]: {c: int(v) for c, v in zip(cols, r[1:])} for r in rows[1:]}

def pa_fares():
    """(origin_stop, destination_stop) -> INR for Purple/Aqua; District Court maps by line."""
    M = read_matrix()
    ids = [s for l in ("PURPLE", "AQUA") for s, *_ in STATIONS[l]]
    line_of = {s: l for l in ("PURPLE", "AQUA") for s, *_ in STATIONS[l]}
    out = {}
    for o in ids:
        for d in ids:
            if o == d or {o, d} == {"CVC_PU", "CVC_AQ"}:
                continue
            ro, cd = o, d
            # a District Court endpoint uses the column/row of the line of the other end
            if o in ("CVC_PU", "CVC_AQ"):
                ro = "CVC_PU" if line_of[d] == "PURPLE" else "CVC_AQ"
            if d in ("CVC_PU", "CVC_AQ"):
                cd = "CVC_PU" if line_of[o] == "PURPLE" else "CVC_AQ"
            out[(o, d)] = M[ro][cd]
    return out

def pink_fares():
    """Printed Pink Line fare chart (data/fares_pink.csv, read from data/source/fare_chart_pink.png)."""
    rows = list(csv.reader(open(DATA / "fares_pink.csv")))
    cols = rows[0][1:]
    assert cols == [s for s, *_ in STATIONS["PINK"]], "fares_pink.csv stations/order differ from STATIONS"
    return {(r[0], c): int(v) for r in rows[1:] for c, v in zip(cols, r[1:]) if r[0] != c}

fares = pa_fares()
fares.update(pink_fares())

# ---------------------------------------------------------------- trips
def hms(sec):
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"

def tsec(s):
    h, m = s.split(":")
    return int(h) * 3600 + int(m) * 60

def departures(d):
    out = []
    bands = d["bands"]
    for i, (a, b, hw) in enumerate(bands):
        t, end = tsec(a), tsec(b)
        last = i == len(bands) - 1
        while t < end or (last and t <= tsec(d["last_departure"])):
            out.append(t)
            t += hw
    return out

trips, stop_times, shape_rows = [], [], []
for line, (rel, short, long_, *_c) in ROUTES.items():
    pts, cum = shapes[line]
    seq = [s for s, *_ in STATIONS[line]]
    c = chain[line]
    run = TT["lines"][line]["run_seconds"]
    for did, d in TT["lines"][line]["directions"].items():
        did_i = int(did)
        shape_id = f"{line}_{did}"
        if did_i == 0:
            order, ch = seq, c
            for i, (p, cm) in enumerate(zip(pts, cum), 1):
                shape_rows.append((shape_id, p, i, cm))
        else:
            order = seq[::-1]
            L = cum[-1]
            ch = [L - x for x in c[::-1]]
            for i, (p, cm) in enumerate(zip(pts[::-1], [L - x for x in cum[::-1]]), 1):
                shape_rows.append((shape_id, p, i, cm))
        span = ch[-1] - ch[0]
        for dep in departures(d):
            trip_id = f"{line}_{did}_{hms(dep).replace(':', '')}"
            trips.append({"route_id": line, "service_id": SERVICE_ID, "trip_id": trip_id,
                          "trip_headsign": d["headsign"], "direction_id": did_i, "shape_id": shape_id})
            for k, (sid, cm) in enumerate(zip(order, ch), 1):
                t = dep + round(run * (cm - ch[0]) / span)
                stop_times.append({"trip_id": trip_id, "arrival_time": hms(t), "departure_time": hms(t),
                                   "stop_id": sid, "stop_sequence": k, "pickup_type": 0,
                                   "drop_off_type": 0, "timepoint": 1,
                                   "shape_dist_traveled": f"{cm:.1f}"})

# ---------------------------------------------------------------- write
def write(name, fields, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

OUT.mkdir(exist_ok=True)
for old in OUT.glob("*.txt"):
    old.unlink()

write("agency.txt", ["agency_id", "agency_name", "agency_url", "agency_timezone", "agency_lang", "agency_phone"],
      [{"agency_id": a, "agency_name": n, "agency_url": u, "agency_timezone": "Asia/Kolkata", "agency_lang": "en",
        "agency_phone": ph} for a, (n, u, ph) in AGENCIES.items()])
write("routes.txt", ["route_id", "agency_id", "route_short_name", "route_long_name", "route_type",
                     "route_color", "route_text_color", "route_sort_order"],
      [{"route_id": r, "agency_id": AGENCY_OF[r], "route_short_name": v[1], "route_long_name": v[2],
        "route_type": 1, "route_color": v[3], "route_text_color": v[4], "route_sort_order": i}
       for i, (r, v) in enumerate(ROUTES.items(), 1)])
write("stops.txt", ["stop_id", "stop_code", "stop_name", "stop_desc", "stop_lat", "stop_lon", "zone_id", "location_type", "parent_station"], stops)
write("calendar.txt", ["service_id", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
                       "start_date", "end_date"],
      [{"service_id": SERVICE_ID, **{d: 1 for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")},
        "start_date": FEED_START, "end_date": FEED_END}])
write("trips.txt", ["route_id", "service_id", "trip_id", "trip_headsign", "direction_id", "shape_id"], trips)
write("stop_times.txt", ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence", "pickup_type",
                         "drop_off_type", "timepoint", "shape_dist_traveled"], stop_times)
write("shapes.txt", ["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence", "shape_dist_traveled"],
      [{"shape_id": s, "shape_pt_lat": f"{p[0]:.6f}", "shape_pt_lon": f"{p[1]:.6f}", "shape_pt_sequence": i,
        "shape_dist_traveled": f"{cm:.1f}"} for s, p, i, cm in shape_rows])

fare_agency = lambda stop_id: AGENCY_OF[stop_line[stop_id]]  # the operator of the origin stop sells the ticket
prices = sorted(set(fares.values()))
write("fare_attributes.txt", ["fare_id", "price", "currency_type", "payment_method", "transfers", "agency_id"],
      [{"fare_id": f"{a}_{p}", "price": f"{p:.2f}", "currency_type": "INR", "payment_method": 1, "transfers": "",
        "agency_id": a} for a, p in sorted({(fare_agency(o), p) for (o, _d), p in fares.items()})])
zone = {s["stop_id"]: s["zone_id"] for s in stops if s["location_type"] == 0}
seen, rules = set(), []
for (o, d), p in sorted(fares.items()):
    key = (zone[o], zone[d])
    if key in seen or key[0] == key[1]:
        continue
    seen.add(key)
    rules.append({"fare_id": f"{fare_agency(o)}_{p}", "route_id": "", "origin_id": key[0], "destination_id": key[1]})
write("fare_rules.txt", ["fare_id", "route_id", "origin_id", "destination_id"], rules)
# Marathi translations (data/translations_mr.json is the editable source)
MR = json.load(open(DATA / "translations_mr.json", encoding="utf-8"))
tr = []
def add(table, field, text, record_id="", field_value=""):
    tr.append({"table_name": table, "field_name": field, "language": "mr", "translation": text,
               "record_id": record_id, "record_sub_id": "", "field_value": field_value})
for aid, text in MR["agency_names"].items():
    add("agency", "agency_name", text, aid)
for rid, v in MR["routes"].items():
    add("routes", "route_short_name", v["short"], rid)
    add("routes", "route_long_name", v["long"], rid)
for en, mr in MR["headsigns"].items():
    add("trips", "trip_headsign", mr, field_value=en)
all_stop_names = {**{k: v["name"] for k, v in MR["stops"].items()}, **MR["parent_station"]}
for s in stops:
    add("stops", "stop_name", all_stop_names[s["stop_id"]], s["stop_id"])
    if s["stop_desc"]:
        add("stops", "stop_desc", MR["stop_desc"][s["stop_id"]], s["stop_id"])
write("translations.txt", ["table_name", "field_name", "language", "translation", "record_id", "record_sub_id", "field_value"], tr)
write("attributions.txt", ["attribution_id", "organization_name", "is_producer", "is_operator", "is_authority", "attribution_url"],
      [{"attribution_id": "osm", "organization_name": "OpenStreetMap contributors (track geometry and station coordinates, ODbL)",
        "is_producer": 1, "is_operator": 0, "is_authority": 0, "attribution_url": "https://www.openstreetmap.org/copyright"},
       {"attribution_id": "mahametro", "organization_name": "Maharashtra Metro Rail Corporation Limited (Maha-Metro): Lines 1 and 2 timetable and fare chart",
        "is_producer": 0, "is_operator": 1, "is_authority": 0, "attribution_url": "https://www.punemetrorail.org"},
       {"attribution_id": "pitcmrl", "organization_name": "Pune IT City Metro Rail Limited (PITCMRL): Line 3 timetable and fare chart",
        "is_producer": 0, "is_operator": 1, "is_authority": 0, "attribution_url": "https://punerimetro.in"}])
write("feed_info.txt", ["feed_publisher_name", "feed_publisher_url", "feed_lang", "default_lang", "feed_start_date", "feed_end_date", "feed_version", "feed_contact_url"],
      [{"feed_publisher_name": "Pune Metro GTFS (unofficial)", "feed_publisher_url": "https://github.com/TracksideTransport/Pune-Metro-GTFS",
        "feed_lang": "en", "default_lang": "en", "feed_start_date": FEED_START, "feed_end_date": FEED_END, "feed_version": "2026-11-27.2",
        "feed_contact_url": "https://github.com/TracksideTransport/Pune-Metro-GTFS/issues"}])

with zipfile.ZipFile(ROOT / "pune-metro-gtfs.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(OUT.glob("*.txt")):
        z.write(f, f.name)

print(f"stops={len(stops)} trips={len(trips)} stop_times={len(stop_times)} shapes={len(shape_rows)} "
      f"fare_rules={len(rules)} prices={prices}")
print("shape km:", {k: round(v / 1000, 2) for k, v in shape_len.items()})
