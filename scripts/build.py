"""Build GTFS feeds from operators/<slug>/operator.yaml.

Usage:
  python scripts/build.py --all
  python scripts/build.py cootracero transgracol
  python scripts/build.py path/to/operator.yaml

Writes dist/<slug>.zip per operator with status 'timetable' and dist/index.json.
Operators with status 'routes-only' are validated but not built.
"""
import argparse
import csv
import datetime as dt
import io
import json
import sys
import zipfile
from pathlib import Path

from gtfslib import DAYS, ROOT, build_shape, expand_departures, read_geometries, fill_run_times, read_segments, load_operator, load_stops, operator_slugs, to_minutes, validate

DIST = ROOT / "dist"
DAY_NAMES = dict(zip(DAYS, ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]))


def hhmmss(m):
    return f"{m // 60:02d}:{m % 60:02d}:00"


def table(rows, fields):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def build(cfg, stops, out_dir):
    a = cfg["agency"]
    agency_id = cfg["slug"]
    start = str(cfg.get("valid_from") or dt.date.today().strftime("%Y%m%d")).replace("-", "")
    end = str(cfg.get("valid_until") or (dt.date.today() + dt.timedelta(days=365)).strftime("%Y%m%d")).replace("-", "")
    t = {k: [] for k in ("routes", "trips", "stop_times", "calendar")}
    used, services, shapes = set(), {}, {}
    segments = read_segments(cfg["slug"])
    geoms = read_geometries(cfg["slug"])
    t["shapes"] = []
    for r in cfg["routes"]:
        t["routes"].append({
            "route_id": r["id"], "agency_id": agency_id,
            "route_short_name": r.get("short_name", ""),
            "route_long_name": r.get("long_name") or " - ".join(stops[s]["name"] for s in (r["stops"][0], r["stops"][-1])),
            "route_type": r.get("route_type", 3),
        })
        used.update(r["stops"])
        rt, exact = fill_run_times(r["stops"], r["run_times"], stops, segments)
        directions = {0: (r["stops"], rt, exact)}
        if r.get("bidirectional", True):
            if r.get("return_stops"):
                rs = r["return_stops"]
                rrt = r.get("return_run_times") or [0] + [None] * (len(rs) - 1)
                directions[1] = (rs, *fill_run_times(rs, rrt, stops, segments))
                used.update(rs)
            else:
                directions[1] = (r["stops"][::-1], [rt[-1] - x for x in rt[::-1]], exact[::-1])
        for j, sv in enumerate(r["service"]):
            key = tuple(d in sv["days"] for d in DAYS)
            sid = services.setdefault(key, "S" + "".join("1" if x else "0" for x in key))
            dirn = sv.get("direction", "both")
            for direction, (seq, drt, dex) in directions.items():
                if (dirn == "outbound" and direction == 1) or (dirn == "return" and direction == 0):
                    continue
                shape_id = f"{r['id']}_{direction}"
                if shape_id not in shapes:
                    shapes[shape_id] = build_shape(seq, geoms)
                    if shapes[shape_id]:
                        t["shapes"] += [{"shape_id": shape_id, "shape_pt_lat": f"{la:.5f}", "shape_pt_lon": f"{lo:.5f}",
                                         "shape_pt_sequence": n + 1, "shape_dist_traveled": round(d)}
                                        for n, (la, lo, d) in enumerate(shapes[shape_id][0])]
                shp = shapes[shape_id]
                if direction == 1 and sv.get("return_departures"):
                    deps = sv["return_departures"]
                else:
                    deps = expand_departures(sv)
                for n, dep in enumerate(deps):
                    trip_id = f"{r['id']}_{direction}_{j}_{n}"
                    t["trips"].append({"route_id": r["id"], "service_id": sid, "trip_id": trip_id,
                                       "trip_headsign": stops[seq[-1]]["name"], "direction_id": direction,
                                       "shape_id": shape_id if shp else ""})
                    base = to_minutes(dep)
                    for k, (s, off, ex) in enumerate(zip(seq, drt, dex)):
                        tm = hhmmss(base + off)
                        t["stop_times"].append({"trip_id": trip_id, "arrival_time": tm, "departure_time": tm,
                                                "stop_id": s, "stop_sequence": k + 1, "timepoint": int(ex),
                                                "shape_dist_traveled": round(shp[1][k]) if shp else ""})
    for key, sid in services.items():
        t["calendar"].append({"service_id": sid, **{DAY_NAMES[d]: int(x) for d, x in zip(DAYS, key)},
                              "start_date": start, "end_date": end})
    files = {
        "agency.txt": table([{"agency_id": agency_id, "agency_name": a["name"], "agency_url": a["url"],
                              "agency_timezone": a["timezone"], "agency_lang": a.get("lang", "es"),
                              "agency_phone": a.get("phone", ""), "agency_email": a.get("email", "")}],
                            ["agency_id", "agency_name", "agency_url", "agency_timezone", "agency_lang",
                             "agency_phone", "agency_email"]),
        "stops.txt": table([{"stop_id": s, "stop_name": stops[s]["name"], "stop_lat": stops[s]["lat"],
                             "stop_lon": stops[s]["lon"]} for s in sorted(used)],
                           ["stop_id", "stop_name", "stop_lat", "stop_lon"]),
        "routes.txt": table(t["routes"], ["route_id", "agency_id", "route_short_name", "route_long_name", "route_type"]),
        "trips.txt": table(t["trips"], ["route_id", "service_id", "trip_id", "trip_headsign", "direction_id", "shape_id"]),
        "stop_times.txt": table(t["stop_times"], ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence", "timepoint", "shape_dist_traveled"]),
        "calendar.txt": table(t["calendar"], ["service_id", "monday", "tuesday", "wednesday", "thursday", "friday",
                                              "saturday", "sunday", "start_date", "end_date"]),
        "feed_info.txt": table([{"feed_publisher_name": "ColombiaTransit",
                                 "feed_publisher_url": "https://github.com/ColombiaTransit/colombia-intercity-gtfs",
                                 "feed_lang": "es", "feed_contact_url": "https://github.com/ColombiaTransit/colombia-intercity-gtfs/issues", "feed_start_date": start, "feed_end_date": end,
                                 "feed_version": dt.date.today().isoformat()}],
                               ["feed_publisher_name", "feed_publisher_url", "feed_lang", "feed_contact_url", "feed_start_date",
                                "feed_end_date", "feed_version"]),
    }
    if t["shapes"]:
        files["shapes.txt"] = table(t["shapes"], ["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence",
                                                  "shape_dist_traveled"])
    out_dir.mkdir(parents=True, exist_ok=True)
    zp = out_dir / f"{cfg['slug']}.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in files.items():
            z.writestr(name, body)
    return zp, {"routes": len(t["routes"]), "trips": len(t["trips"]), "stops": len(used),
                "shapes": len({x["shape_id"] for x in t["shapes"]})}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("operators", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--out", default=str(DIST))
    ap.add_argument("--stops", help="local stops.csv (default: STOPS_CSV env, cache or download)")
    args = ap.parse_args()
    targets = operator_slugs() if args.all else args.operators
    if not targets:
        ap.error("give operator slugs or --all")
    stops = load_stops(args.stops)
    out = Path(args.out)
    index, failed = [], False
    for tg in targets:
        cfg = load_operator(tg)
        errs = validate(cfg, stops)
        if errs:
            failed = True
            print(f"✗ {cfg['slug']}"); [print("   ", x) for x in errs]
            continue
        if cfg["status"] != "timetable":
            print(f"- {cfg['slug']}: {cfg['status']}, no feed built")
            index.append({"slug": cfg["slug"], "name": cfg["agency"]["name"], "status": cfg["status"]})
            continue
        try:
            zp, stats = build(cfg, stops, out)
        except ValueError as ex:
            failed = True
            print(f"✗ {cfg['slug']}: {ex}")
            continue
        print(f"✓ {cfg['slug']}: {zp} {stats}")
        index.append({"slug": cfg["slug"], "name": cfg["agency"]["name"], "status": cfg["status"],
                      "feed": zp.name, **stats})
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
