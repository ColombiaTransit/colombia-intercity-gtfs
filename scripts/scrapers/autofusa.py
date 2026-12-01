"""Scrape Autofusa's online ticket search (autofusa.com/tiquetes1n.php) and generate
operators/autofusa/operator.yaml.

    python scripts/scrapers/autofusa.py            # scrape next Wednesday, Saturday, Sunday + generate
    python scripts/scrapers/autofusa.py --no-scrape  # regenerate operator.yaml from raw/latest.csv

For every origin/destination pair of the search form one POST per sample day. Results are written
to operators/autofusa/raw/latest.csv. Departures from one origin at the same time towards destinations
on the way (road via it at most 5% longer than direct, GraphHopper road distances cached in
operators/autofusa/road_km.csv) are merged into one trip ending at the furthest destination.
"""
import argparse
import csv
import datetime as dt
import html
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gtfslib import OPERATORS_DIR, load_stops  # noqa: E402
from segments import GraphHopper  # noqa: E402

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


class Road:
    """Road distances (km) between stops from GraphHopper, cached in operators/autofusa/road_km.csv."""
    FILE = OP / "road_km.csv"

    def __init__(self, stops):
        self.stops = stops
        self.km = {}
        if self.FILE.exists():
            for r in csv.DictReader(open(self.FILE, encoding="utf-8")):
                self.km[(r["from_stop"], r["to_stop"])] = float(r["km"])
        url = os.environ.get("GRAPHHOPPER_URL", "")
        self.gh = GraphHopper(url) if url else None
        self.used = set()

    def __call__(self, a, b):
        self.used.add((a, b))
        if (a, b) not in self.km and self.gh:
            sa, sb = dict(self.stops[a], stop_id=a), dict(self.stops[b], stop_id=b)
            try:
                self.km[(a, b)] = round(self.gh.route(sa, sb)[0] / 1000, 1)
            except RuntimeError as e:
                print(e, file=sys.stderr)
        return self.km.get((a, b))

    def save(self):
        with open(self.FILE, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["from_stop", "to_stop", "km"])
            for k in sorted(self.used & set(self.km)):
                w.writerow([*k, self.km[k]])


def merge(origin, dests, road, tolerance=1.05):
    """Group destinations served by departures at the same time from one origin into trips: a destination
    is an intermediate stop of the trip to a further destination when the road via it is at most 5% longer
    than the direct road. Without a known road distance destinations stay separate trips."""
    dist = {s: road(origin, s) for s in set(dests)}
    left = sorted(dist, key=lambda s: -(dist[s] or 0))
    patterns = []
    while left:
        far = left.pop(0)
        group = []
        if dist[far]:
            for s in left:
                via = road(s, far)
                if dist[s] and via and dist[s] + via <= tolerance * dist[far]:
                    group.append(s)
        left = [s for s in left if s not in group]
        patterns.append(tuple([origin] + sorted(group, key=lambda s: dist[s]) + [far]))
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
    road = Road(stops)
    for (day_type, o, t), ds in sorted(by.items()):
        for p in merge(o, ds, road):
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
           "  Departures from one origin at the same time towards destinations on the way (road via the stop at most",
           "  5% longer, GraphHopper distances) are merged into one trip ending at the furthest destination.",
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
    road.save()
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
