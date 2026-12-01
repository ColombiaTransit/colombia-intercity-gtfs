"""Find OSM places/stops by name inside a bounding box via the org Overpass server.

    OVERPASS_URL=... python scripts/overpass_lookup.py --bbox 6.30,-75.62,7.00,-75.30 \
        --names "Hatillo|Matazano|Hoyo Rico" --out candidates.csv

Prints and writes: osm_type, osm_id, name, kind, lat, lon (ways/relations: center).
"""
import argparse
import csv
import json
import os
import sys
import urllib.parse
import urllib.request


def candidates():
    url = os.environ.get("OVERPASS_URL", "")
    if not url:
        sys.exit("OVERPASS_URL is not set")
    base = url.rstrip("/")
    if base.endswith("interpreter"):
        return [base]
    return [url, base + "/interpreter", base + "/api/interpreter"]


def post(q):
    import urllib.error
    body = urllib.parse.urlencode({"data": q}).encode()
    for url in candidates():
        for method in ("POST", "GET"):
            u = url if method == "POST" else url + ("&" if "?" in url else "?") + body.decode()
            req = urllib.request.Request(u, data=body if method == "POST" else None, method=method,
                                         headers={"User-Agent": "colombia-intercity-gtfs"})
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                print(f"{method} {url}: HTTP {e.code} {e.read()[:200]!r}", file=sys.stderr)
            except json.JSONDecodeError as e:
                print(f"{method} {url}: not JSON ({e})", file=sys.stderr)
    sys.exit("no working Overpass endpoint")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", default="", help="south,west,north,east")
    ap.add_argument("--names", default="", help="regex on name (case-insensitive)")
    ap.add_argument("--municipality-of", default="",
                    help="comma-separated lat,lon;lat,lon points: print the admin_level 6-8 areas of each")
    ap.add_argument("--out", default="overpass_candidates.csv")
    a = ap.parse_args()
    if a.municipality_of:
        for pt in a.municipality_of.split(";"):
            lat, lon = pt.split(",")
            d = post(f'[out:json];is_in({lat},{lon})->.a;area.a["admin_level"~"^(6|7|8)$"];out tags;')
            names = [e["tags"].get("admin_level", "") + ":" + e["tags"].get("name", "") for e in d.get("elements", [])]
            print(f"{lat},{lon} -> {'; '.join(names) or '?'}")
        return
    rx = a.names.replace('"', '\\"')
    q = f"""[out:json][timeout:120];
(
  nwr["place"]["name"~"{rx}",i]({a.bbox});
  nwr["highway"="bus_stop"]["name"~"{rx}",i]({a.bbox});
  nwr["amenity"="bus_station"]["name"~"{rx}",i]({a.bbox});
  nwr["landuse"="residential"]["name"~"{rx}",i]({a.bbox});
);
out center tags;"""
    data = post(q)
    rows = []
    for e in data.get("elements", []):
        t = e.get("tags", {})
        lat = e.get("lat") or e.get("center", {}).get("lat")
        lon = e.get("lon") or e.get("center", {}).get("lon")
        kind = t.get("place") or t.get("highway") or t.get("amenity") or t.get("landuse") or ""
        rows.append({"osm_type": e["type"], "osm_id": e["id"], "name": t.get("name", ""), "kind": kind,
                     "lat": f"{lat:.7f}", "lon": f"{lon:.7f}"})
    rows.sort(key=lambda r: (r["name"].lower(), r["kind"]))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["osm_type", "osm_id", "name", "kind", "lat", "lon"])
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(",".join(str(v) for v in r.values()))
    print(f"{len(rows)} candidates", file=sys.stderr)


if __name__ == "__main__":
    main()
