# Pune Metro – static GTFS

[![Validate GTFS](https://github.com/TracksideTransport/Pune-Metro-GTFS/actions/workflows/validate.yml/badge.svg)](https://github.com/TracksideTransport/Pune-Metro-GTFS/actions/workflows/validate.yml)

Unofficial static GTFS feed for Pune Metro (Purple, Aqua and Pink lines). No GTFS-Realtime.

* `pune-metro-gtfs.zip` – the feed (also unpacked in `gtfs/`). Valid 2026-11-27 → 2027-11-26.
* 2 operators (agencies) · 3 routes · 53 stops (52 platform stops + the District Court parent station) · 781 trips · fares for every station pair (INR).
* **Operators:** Lines 1 and 2 (Purple, Aqua) are run by Maha-Metro (https://www.punemetrorail.org); Line 3 (Pink) by Pune IT City Metro Rail Limited, PITCMRL (https://punerimetro.in). They are separate `agency.txt` rows, and fares are issued per operator (`MAHAMETRO_*` and `PITCMRL_*` fare ids).

Rebuild: `python3 scripts/build_gtfs.py && python3 scripts/validate.py` (standard library only).
CI (`.github/workflows/validate.yml`) rebuilds the feed and fails if the committed `gtfs/`/zip are stale, runs `scripts/validate.py`, and runs the MobilityData GTFS Validator (fails on errors; warnings are listed in the log and the uploaded report).
Refresh OSM extracts: `python3 scripts/fetch_osm.py`.

## Sources
| Data | Source |
|---|---|
| Purple/Aqua timetable | Timetable poster w.e.f. 15 Aug 2025 (06:00–23:00; 6 min peak / 10 min off-peak; 34 min Purple, 37 min Aqua) |
| Pink timetable | `pink-line-time-table.pdf` (first 06:00; last Maan 22:30, last District Court 23:40; 5 min 30 s peak / 10 min; 45 min) |
| Purple/Aqua fares | Official fare-matrix image (`data/source/fare_chart_purple_aqua.png`), read with Tesseract OCR (multi-variant voting), cross-checked cell vs. mirror cell |
| Pink fares | Official Pink Line fare-matrix image (`data/source/fare_chart_pink.png`), read by cell colour (each fare has its own fill) and cross-checked with OCR |
| Stations, track shapes | OpenStreetMap contributors (ODbL), `data/osm/` |

## Modelling choices and caveats
* **Timetable is generated**, not scraped: explicit trips on a regular grid inside each band (`data/timetable.json`). One `DAILY` service for all 7 days. Stop times are spread along the line in proportion to distance; arrival = departure (no dwell).
* The old Commuter Guide (06:00–22:00, 7.5 min) is superseded by the 15 Aug 2025 poster and is **not** used.
* Last departures are inclusive: 23:00 (Purple/Aqua, both directions), 22:30 Maan→District Court and 23:40 District Court→Maan (Pink, as printed – the asymmetry looks odd; check against the operator).
* **District Court** is one parent station (`CVC`) with three platform stops: `CVC_PU`, `CVC_AQ`, `CVC_PK`. No `transfers.txt` is needed (same parent).
* Range Hills (Purple) exists on the map but is not in the fare chart/timetables and is omitted.
* Pink Shivajinagar and Purple Shivaji Nagar are separate stops; no walking transfer is encoded (not documented).
* **Transfers:** `fare_attributes.txt` leaves `transfers` blank (unlimited) and has no `transfer_duration`; no source documents a transfer window, so none is asserted.
* **Fares** use GTFS Fares v1 (zones per station, so through-journeys across District Court are covered). The Purple/Aqua matrix is not perfectly symmetric as printed: 11 ordered pairs differ by direction and are kept as printed. Bopodi→District Court is 20 in the Purple column and 25 in the Aqua column of the source; the Purple value (20) is used.
* **Pink fares are the printed chart** (`data/fares_pink.csv`): all 506 ordered pairs, symmetric. They also match, exactly, a distance-slab rule applied to along-track distance (≤2 km ₹12, ≤4 km ₹25, ≤8 km ₹37, ≤12 km ₹43, ≤18 km ₹49, else ₹62), which is a useful sanity check but is not used to build the feed. No fares exist between Pink and Purple/Aqua stations: the operators publish none, and they are separate operators with separate charts.
* Shapes are the OSM route-relation geometry (single alignment reused for both directions). Stitched lengths: Purple 16.6 km (official 17.5), Aqua 14.56 km (14.5), Pink 22.7 km (23.3).
* OpenStreetMap is listed in `attributions.txt` as `is_producer` because GTFS requires a role; it supplied the source geometry and coordinates, it did not produce this feed.
* Station names follow the official fare chart; RTO Pune is also signed "Mangalwar Peth" in OSM.

## Marathi
`translations.txt` carries Marathi (`mr`) for the two agencies, routes, headsigns, all stop names and stop descriptions (72 rows). English stays the default text (`feed_info.default_lang = en`). The text lives in `data/translations_mr.json`, with a `source` per stop:
* `punemetro_fare_chart_mr` (27 stops): the official Marathi on the operator's Marathi fare chart (https://www.punemetrorail.org/fare_chart.aspx, Marathi tab), checked name by name. This replaced earlier OpenStreetMap `name:mr` text, which differed for 7 stations and was wrong for Mahatma Phule Mandai (मंदाई instead of the official मंडई).
* `pink_fare_chart` (22 stops): the official Marathi on the Pink Line fare chart.
* District Court (3 platforms): "जिल्हा न्यायालय", the name shared by both charts. The Purple/Aqua chart adds "(डिस्ट्रिक्ट कोर्ट)" and the Pink chart ", पुणे"; those qualifiers are dropped.
* **Not verified:** the agency names (पुणे मेट्रो (महामेट्रो), पुणे मेट्रो लाईन ३ …) and the line names (पर्पल / ॲक्वा / पिंक लाईन) are transliterations of the English branding; no official Marathi source was found. The stop description "मंगळवार पेठ म्हणूनही ओळखले जाते" for RTO Pune follows the Commuter Guide map, which labels that station Mangalwar Peth.

## Station codes
`stop_code` holds the three-letter codes printed on the Purple/Aqua fare chart (PIM, STG, ..., RAW). District Court is `CVC` on the parent station and on its Purple and Aqua platforms. Pink Line stops have no code because the Pink chart prints none; the Pink `stop_id`s (MAN, MDC, ...) are this feed's own identifiers, not official codes.

## License
Open Data Commons Open Database License (ODbL) 1.0, see `LICENSE`. This is required for the OpenStreetMap-derived shapes and station coordinates (© OpenStreetMap contributors, https://www.openstreetmap.org/copyright), so attribute OpenStreetMap when you use the feed. Timetable and fare facts come from Pune Metro's published material; the ODbL here covers this compilation and does not claim rights over the operator's own content.
