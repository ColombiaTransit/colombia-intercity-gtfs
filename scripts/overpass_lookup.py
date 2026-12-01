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


def endpoint():
    url = os.environ.get("OVERPASS_URL", "").rstrip("/")
    if not url:
        sys.exit("OVERPASS_URL is not set")
    return url if url.endswith("interpreter") else url + "/api/interpreter"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", required=True, help="south,west,north,east")
    ap.add_argument("--names", required=True, help="regex on name (case-insensitive)")
    ap.add_argument("--out", default="overpass_candidates.csv")
    a = ap.parse_args()
    rx = a.names.replace('"', '\\"')
    q = f"""[out:json][timeout:120];
(
  nwr["place"]["name"~"{rx}",i]({a.bbox});
  nwr["highway"="bus_stop"]["name"~"{rx}",i]({a.bbox});
  nwr["amenity"="bus_station"]["name"~"{rx}",i]({a.bbox});
  nwr["landuse"="residential"]["name"~"{rx}",i]({a.bbox});
);
out center tags;"""
    req = urllib.request.Request(endpoint(), data=urllib.parse.urlencode({"data": q}).encode(),
                                 headers={"User-Agent": "colombia-intercity-gtfs"})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.load(r)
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
