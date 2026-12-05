"""Merge the per-operator feeds into one GTFS feed.

    python scripts/merge.py dist/*.zip --out merged/colombia-intercity-gtfs.zip

- agency_id is already the operator slug; route_id, service_id, trip_id and shape_id are prefixed with
  "<slug>:" so ids from different operators can never clash.
- Stops all come from colombia-stops, so the same stop_id means the same stop: every stop is written once.
  Differing rows for one stop_id (name/lat/lon) are an error.
- feed_info: one row, start date = earliest, end date = latest of the input feeds.
Prints a hash of the content (without feed_info) so callers can tell whether anything changed.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import sys
import zipfile
from pathlib import Path

PREFIX = {  # file -> columns that get the "<slug>:" prefix
    "routes.txt": ["route_id"],
    "trips.txt": ["route_id", "service_id", "trip_id", "shape_id"],
    "stop_times.txt": ["trip_id"],
    "calendar.txt": ["service_id"],
    "calendar_dates.txt": ["service_id"],
    "shapes.txt": ["shape_id"],
    "frequencies.txt": ["trip_id"],
    "networks.txt": ["network_id"],
    "route_networks.txt": ["network_id", "route_id"],
    "areas.txt": ["area_id"],
    "stop_areas.txt": ["area_id"],
    "fare_media.txt": ["fare_media_id"],
    "fare_products.txt": ["fare_product_id", "fare_media_id"],
    "fare_leg_rules.txt": ["leg_group_id", "network_id", "from_area_id", "to_area_id", "fare_product_id"],
}
ORDER = ["agency.txt", "stops.txt", "routes.txt", "trips.txt", "stop_times.txt", "frequencies.txt", "calendar.txt",
         "calendar_dates.txt", "shapes.txt", "networks.txt", "route_networks.txt", "areas.txt", "stop_areas.txt",
         "fare_media.txt", "fare_products.txt", "fare_leg_rules.txt", "feed_info.txt"]


def read(z, name):
    if name not in z.namelist():
        return None, []
    rows = list(csv.DictReader(io.StringIO(z.read(name).decode("utf-8-sig"))))
    header = next(csv.reader(io.StringIO(z.read(name).decode("utf-8-sig"))), [])
    return header, rows


def write(header, rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=header, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def merge(zips):
    headers = {n: [] for n in ORDER}
    rows = {n: [] for n in ORDER}
    stops, errors, feeds = {}, [], []
    starts, ends = [], []
    for zp in zips:
        slug = Path(zp).stem
        with zipfile.ZipFile(zp) as z:
            (_, ag) = read(z, "agency.txt")
            if {a["agency_id"] for a in ag} != {slug}:
                errors.append(f"{zp}: agency_id {[a['agency_id'] for a in ag]} is not the file slug {slug}")
            feeds.append(slug)
            for name in ORDER:
                header, rs = read(z, name)
                if header is None:
                    continue
                headers[name] += [h for h in header if h not in headers[name]]
                if name == "feed_info.txt":
                    starts += [r["feed_start_date"] for r in rs if r.get("feed_start_date")]
                    ends += [r["feed_end_date"] for r in rs if r.get("feed_end_date")]
                    continue
                if name == "stops.txt":
                    for r in rs:
                        old = stops.get(r["stop_id"])
                        if old is None:
                            stops[r["stop_id"]] = r
                        elif {k: old.get(k, "") for k in r} != r:
                            errors.append(f"stop {r['stop_id']} differs: {old} vs {r} ({slug})")
                    continue
                for r in rs:
                    for col in PREFIX.get(name, []):
                        if r.get(col):
                            r[col] = f"{slug}:{r[col]}"
                    rows[name].append(r)
    rows["stops.txt"] = [stops[k] for k in sorted(stops)]
    for name, key in (("routes.txt", "route_id"), ("trips.txt", "trip_id"), ("calendar.txt", "service_id")):
        seen = set()
        for r in rows[name]:
            if r[key] in seen:
                errors.append(f"duplicate {key} {r[key]} in {name}")
            seen.add(r[key])
    out = {n: write(headers[n], rows[n]) for n in ORDER if headers[n] and n != "feed_info.txt"}
    digest = hashlib.sha256("".join(out[n] for n in ORDER if n in out).encode()).hexdigest()
    out["feed_info.txt"] = write(
        ["feed_publisher_name", "feed_publisher_url", "feed_lang", "feed_contact_url", "feed_start_date",
         "feed_end_date", "feed_version"],
        [{"feed_publisher_name": "ColombiaTransit",
          "feed_publisher_url": "https://github.com/ColombiaTransit/colombia-intercity-gtfs",
          "feed_lang": "es", "feed_contact_url": "https://github.com/ColombiaTransit/colombia-intercity-gtfs/issues",
          "feed_start_date": min(starts) if starts else "", "feed_end_date": max(ends) if ends else "",
          "feed_version": f"{dt.date.today().isoformat()}-{digest[:8]}"}])
    stats = {"operators": len(feeds), "stops": len(stops), "routes": len(rows["routes.txt"]),
             "trips": len(rows["trips.txt"]), "shapes": len({r["shape_id"] for r in rows["shapes.txt"]})}
    return out, digest, stats, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zips", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out, digest, stats, errors = merge(sorted(a.zips))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(1)
    p = Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ORDER:
            if name in out:
                z.writestr(name, out[name])
    p.with_suffix(".sha256").write_text(digest + "\n")
    print(f"{p}: {stats} content {digest[:12]}")


if __name__ == "__main__":
    main()
