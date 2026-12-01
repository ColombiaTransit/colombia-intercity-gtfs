"""Scrape Autofusa's online ticket search (autofusa.com/tiquetes1n.php) and generate
operators/autofusa/operator.yaml.

    python scripts/scrapers/autofusa.py            # scrape next Wednesday, Saturday, Sunday + generate
    python scripts/scrapers/autofusa.py --no-scrape  # regenerate operator.yaml from raw/latest.csv

For every origin/destination pair of the search form one POST per sample day. Results are written
to operators/autofusa/raw/latest.csv. Departures from one origin at the same time towards destinations
in the same direction (within 50 degrees) are merged into one trip ending at the furthest destination.
"""
import argparse
import csv
import datetime as dt
import html
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gtfslib import OPERATORS_DIR, haversine_km, load_stops  # noqa: E402

BASE = "https://www.autofusa.com/"
OP = OPERATORS_DIR / "autofusa"
RAW = OP / "raw" / "latest.csv"
FIELDS = ["day_type", "date", "origin_id", "origin", "dest_id", "dest", "time", "price", "available",
          "service", "trip_code"]
UA = {"User-Agent": "colombia-intercity-gtfs (https://github.com/ColombiaTransit/colombia-intercity-gtfs)"}


def fetch(url, data=None, tries=3):
    body = urllib.parse.urlencode(data).encode() if data else None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=UA), timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            if k == tries - 1:
                raise
            print(f"  retry {url}: {e}", file=sys.stderr)
            time.sleep(5 * (k + 1))


def options(page, name):
    m = re.search(rf'<select[^>]*name="{name}".*?</select>', page, re.S)
    out = {}
    for v, t in re.findall(r"<option value='(\d+)'[^>]*>(.*?)</option>", m.group(0), re.S):
        out.setdefault(v, html.unescape(t).strip())
    return out


def parse_trips(page):
    trips = []
    for code, hhmm in re.findall(r'name="hor\[(\d+)\]"[^>]*value="(\d{1,2}:\d{2})"', page):
        price = re.search(rf'name="pre\[{code}\]"[^>]*value="([\d.]+)"', page)
        disp = re.search(rf'name="disp\[{code}\]"[^>]*value="(\d+)"', page)
        serv = re.search(rf'<td[^>]*>\s*([^<>]*?)\s*<input type="hidden" name="pre\[{code}\]"', page)
        trips.append({"time": hhmm.zfill(5), "price": price.group(1) if price else "",
                      "available": disp.group(1) if disp else "",
                      "service": html.unescape(serv.group(1)).strip() if serv else "", "trip_code": code})
    return trips


def sample_dates(today=None):
    today = today or dt.date.today()
    def nxt(wd):
        d = today + dt.timedelta(days=1)
        while d.weekday() != wd:
            d += dt.timedelta(days=1)
        return d
    return {"weekday": nxt(2), "sat": nxt(5), "sun": nxt(6)}


def scrape(delay):
    home = fetch(BASE)
    origins = {k: v for k, v in options(home, "arr_age").items() if v.lower() != "internet"}
    dests = options(home, "arrdest")
    rows = []
    for day_type, date in sample_dates().items():
        for oid, oname in origins.items():
            for did, dname in dests.items():
                if oid == did:
                    continue
                page = fetch(BASE + "tiquetes1n.php", {"qveh": "", "op": "grabar", "arr_age": oid,
                                                      "arrdest": did, "fechaida": date.isoformat()})
                for t in parse_trips(page):
                    rows.append({"day_type": day_type, "date": date.isoformat(), "origin_id": oid, "origin": oname,
                                 "dest_id": did, "dest": dname, **t})
                time.sleep(delay)
            print(f"{day_type} {date} {oname}: {sum(1 for r in rows if r['origin_id'] == oid and r['day_type'] == day_type)} trips")
    RAW.parent.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda r: (r["day_type"], r["origin"], r["time"], r["dest"]))
    with open(RAW, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return rows


def bearing(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (float(a["lat"]), float(a["lon"]), float(b["lat"]), float(b["lon"])))
    y = math.sin(lo2 - lo1) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(lo2 - lo1)
    return math.degrees(math.atan2(y, x)) % 360


def merge(origin, dests, stops, max_angle=50):
    """Group destinations reached by one departure into stop patterns (same direction, by distance)."""
    left = sorted(set(dests), key=lambda s: -haversine_km(stops[origin], stops[s]))
    patterns = []
    while left:
        far = left.pop(0)
        bf = bearing(stops[origin], stops[far])
        group = [s for s in left if abs((bearing(stops[origin], stops[s]) - bf + 180) % 360 - 180) <= max_angle]
        left = [s for s in left if s not in group]
        seq = sorted(group, key=lambda s: haversine_km(stops[origin], stops[s])) + [far]
        patterns.append(tuple([origin] + seq))
    return patterns


def slug(s):
    s = s.lower().replace("ñ", "n")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def generate(rows):
    places = {r["autofusa_id"]: r for r in csv.DictReader(open(OP / "places.csv", encoding="utf-8"))}
    stops = load_stops()
    unmapped = sorted({r[k] for r in rows for k in ("origin", "dest")
                       if not places.get(r[k + "_id"], {}).get("stop_id")})
    by = {}
    for r in rows:
        o = places.get(r["origin_id"], {}).get("stop_id")
        d = places.get(r["dest_id"], {}).get("stop_id")
        if not o or not d or o == d:
            continue
        by.setdefault((r["day_type"], o, r["time"]), set()).add(d)
    pats = {}
    for (day_type, o, t), ds in by.items():
        for p in merge(o, ds, stops):
            pats.setdefault(p, {}).setdefault(day_type, set()).add(t)
    days = {"weekday": "[mon, tue, wed, thu, fri]", "sat": "[sat]", "sun": "[sun]"}
    dates = sorted({(r["day_type"], r["date"]) for r in rows})
    out = ["# Autofusa S.A. - GENERATED by scripts/scrapers/autofusa.py, do not edit by hand",
           "agency:", "  name: Autofusa", "  url: https://www.autofusa.com/", '  phone: "+57 301 201 8263"',
           "  timezone: America/Bogota", "  lang: es", "", "status: timetable", "", "sources:",
           f'  - "autofusa.com online ticket search (tiquetes1n.php), sample days {", ".join(f"{a} {b}" for a, b in dates)}"',
           "", "notes: |",
           "  Only departures offered in the online ticket search; the full timetable may have more.",
           "  Sample days: next Wednesday (used for Monday-Friday), Saturday and Sunday. Holidays not modelled.",
           "  Departures from one origin at the same time towards destinations in the same direction (within",
           "  50 degrees) are merged into one trip ending at the furthest destination; stop order by distance.",
           "  Run times and shapes from the org GraphHopper server (bus).",
           f"  Places without a colombia-stops id (trips skipped): {', '.join(unmapped) or 'none'}.",
           "", "routes:"]
    ids = set()
    for p in sorted(pats, key=lambda p: (p[0], p[-1], len(p))):
        short = lambda sid: re.sub(r"^Terminal( de| del)? ", "", stops[sid]["name"])
        rid = slug(short(p[0]) + "-" + short(p[-1]))
        base, n = rid, 2
        while rid in ids:
            rid, n = f"{base}-{n}", n + 1
        ids.add(rid)
        out += [f"  - id: {rid}",
                f"    long_name: {' - '.join(stops[s]['name'] for s in p)}",
                "    stops:"] + [f"      - {s}   # {stops[s]['name']}" for s in p] + [
                f"    run_times: [0{', null' * (len(p) - 1)}]", "    bidirectional: false", "    service:"]
        for dtp, times in sorted(pats[p].items(), key=lambda x: list(days).index(x[0])):
            out += [f"      - days: {days[dtp]}",
                    "        departures: [" + ", ".join(f'"{t}"' for t in sorted(times)) + "]"]
        out.append("")
    (OP / "operator.yaml").write_text("\n".join(out), encoding="utf-8")
    print(f"{len(pats)} routes, {sum(len(t) for v in pats.values() for t in v.values())} departures; unmapped: {unmapped}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-scrape", action="store_true")
    ap.add_argument("--delay", type=float, default=0.3)
    a = ap.parse_args()
    if a.no_scrape:
        rows = list(csv.DictReader(open(RAW, encoding="utf-8")))
    else:
        rows = scrape(a.delay)
    generate(rows)


if __name__ == "__main__":
    main()
