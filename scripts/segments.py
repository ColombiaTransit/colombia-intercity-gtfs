"""Fetch road travel time/distance between consecutive stops from the org GraphHopper server
and store them in operators/<slug>/segments.csv (used by build.py to spread unknown run times).

    GRAPHHOPPER_URL=... python scripts/segments.py yameya [--refresh]
    GRAPHHOPPER_URL=... python scripts/segments.py --all

Existing pairs are kept unless --refresh. Stops come from colombia-stops (STOPS_CSV / STOPS_URL).
"""
import argparse
import csv
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from gtfslib import OPERATORS_DIR, load_operator, load_stops, operator_slugs

FIELDS = ["from_stop", "to_stop", "distance_m", "time_s", "source", "geometry"]


def read_segments(slug):
    p = OPERATORS_DIR / slug / "segments.csv"
    if not p.exists():
        return {}
    with open(p, newline="", encoding="utf-8") as f:
        return {(r["from_stop"], r["to_stop"]): r for r in csv.DictReader(f)}


def encode_polyline(points, precision=5):
    """Google encoded polyline of [(lat, lon), ...]."""
    out, plat, plon, f = [], 0, 0, 10 ** precision
    for lat, lon in points:
        ilat, ilon = round(lat * f), round(lon * f)
        for d in (ilat - plat, ilon - plon):
            v = ~(d << 1) if d < 0 else d << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1f)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        plat, plon = ilat, ilon
    return "".join(out)


class GraphHopper:
    def __init__(self, base):
        if not base:
            sys.exit("GRAPHHOPPER_URL is not set")
        self.base = base if base.endswith("/") else base + "/"
        self.working = None

    def _variants(self, a, b, via=()):
        pts = [("point", f"{a['lat']},{a['lon']}")] + [("point", f"{la},{lo}") for la, lo in via] + \
              [("point", f"{b['lat']},{b['lon']}")]
        extra = [[("pass_through", "true"), ("ch.disable", "true")], []] if via else [[]]
        for path in ("route", "api/1/route"):
            for ex in extra:   # via points: no U-turns at them (pass_through), fall back without it
                q = urllib.parse.urlencode(pts + [("profile", "bus"), ("calc_points", "true"), ("points_encoded", "false"),
                                                  ("instructions", "false")] + ex)
                yield self.base + path + "?" + q

    def route(self, a, b, via=()):
        variants = list(self._variants(a, b, via))
        if self.working is not None:
            variants = [variants[self.working]] + variants
        last = None
        for i, url in enumerate(variants):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "colombia-intercity-gtfs"}),
                                            timeout=60) as r:
                    d = json.load(r)
                p = d["paths"][0]
                if self.working is None:
                    self.working = i
                    print(f"using {url.split('?')[0]}", file=sys.stderr)
                coords = [(c[1], c[0]) for c in p["points"]["coordinates"]]   # (lat, lon)
                return round(p["distance"]), round(p["time"] / 1000), encode_polyline(coords)
            except (urllib.error.HTTPError, urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError) as e:
                body = e.read()[:200] if isinstance(e, urllib.error.HTTPError) else ""
                last = f"{url.split('?')[0]}: {e} {body!r}"
                print("  " + last, file=sys.stderr)
        raise RuntimeError(f"no route {a['stop_id']} -> {b['stop_id']}: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("operators", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    targets = operator_slugs() if args.all else args.operators
    if not targets:
        ap.error("give operator slugs or --all")
    stops = load_stops()
    gh = GraphHopper(os.environ.get("GRAPHHOPPER_URL", ""))
    failed = False
    for slug in targets:
        cfg = load_operator(slug)
        segs = {} if args.refresh else read_segments(slug)
        pairs = []
        for r in cfg.get("routes") or []:
            seq = r.get("stops") or []
            pairs += list(zip(seq, seq[1:]))
            if r.get("bidirectional", True):
                back = r.get("return_stops") or seq[::-1]
                pairs += list(zip(back, back[1:]))
        for a, b in dict.fromkeys(pairs):
            if (a, b) in segs and segs[(a, b)].get("geometry"):
                continue
            via = (cfg.get("via") or {}).get(f"{a}>{b}", [])
            try:
                dist, t, geom = gh.route(stops[a], stops[b], via)
            except RuntimeError as e:
                print(f"✗ {slug}: {e}", file=sys.stderr)
                failed = True
                continue
            segs[(a, b)] = {"from_stop": a, "to_stop": b, "distance_m": dist, "time_s": t,
                            "source": "graphhopper+via" if via else "graphhopper",
                            "geometry": geom}
            print(f"{slug}: {a} -> {b}: {dist / 1000:.1f} km, {t / 60:.0f} min")
        keep = [segs[p] for p in dict.fromkeys(pairs) if p in segs]
        with open(OPERATORS_DIR / slug / "segments.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(keep)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
