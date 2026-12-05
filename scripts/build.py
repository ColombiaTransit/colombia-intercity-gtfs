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


def service_id(route_id, days):
    return route_id + ":" + "-".join(days)


def calendar_tables(route_services, start, end):
    """calendar.txt rows for weekday services; calendar_dates.txt rows for holidays and puentes.

    Per route: on a puente day (Saturday-Tuesday around a holiday on Monday) the services with the
    matching puente_* token run instead of the regular ones; on any other holiday the services with
    the token "holiday" run, or, with holiday_as (e.g. "sun"), the regular services of that weekday.
    """
    d0 = dt.datetime.strptime(start, "%Y%m%d").date()
    d1 = dt.datetime.strptime(end, "%Y%m%d").date()
    hol = holiday_dates(d0, d1)
    puente = {}
    for h in hol:
        if h.weekday() == 0:
            for off, tok in ((-2, "puente_sat"), (-1, "puente_sun"), (0, "puente_mon"), (1, "puente_tue")):
                puente[h + dt.timedelta(days=off)] = tok
    cal, cdates = [], []
    for rid, info in route_services.items():
        sids = info["sids"]
        regular = {sid: set(days) for sid, days in sids.items() if all(d in DAYS for d in days)}
        special = {sid: set(days) for sid, days in sids.items() if sid not in regular}
        for sid, days in regular.items():
            cal.append({"service_id": sid, **{DAY_NAMES[d]: int(d in days) for d in DAYS},
                        "start_date": start, "end_date": end})
        tokens = set().union(*special.values()) if special else set()
        if not tokens and not info["holiday_as"]:
            continue
        day = d0
        while day <= d1:
            wd = DAYS[day.weekday()]
            natural = {sid for sid, days in regular.items() if wd in days}
            target = None
            if puente.get(day) in tokens:
                target = {sid for sid, days in special.items() if puente[day] in days}
            elif day in hol and "holiday" in tokens:
                target = {sid for sid, days in special.items() if "holiday" in days}
            elif day in hol and info["holiday_as"]:
                target = {sid for sid, days in regular.items() if info["holiday_as"] in days}
            if target is not None:
                ds = day.strftime("%Y%m%d")
                cdates += [{"service_id": sid, "date": ds, "exception_type": 2} for sid in sorted(natural - target)]
                cdates += [{"service_id": sid, "date": ds, "exception_type": 1} for sid in sorted(target - natural)]
            day += dt.timedelta(days=1)
    return cal, cdates


def holiday_dates(d0, d1):
    import holidays
    h = holidays.Colombia(years=range(d0.year, d1.year + 1))
    return {d for d in h if d0 <= d <= d1}


def table(rows, fields):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def fare_tables(cfg, stops, route_networks):
    """GTFS Fares v2 from the optional `fares` section: networks (routes: `network`), one area per stop used in a
    leg, fare media (default cash), products and leg rules (by first and last stop of a leg, both directions
    unless `both: false`)."""
    f = cfg.get("fares")
    if not f or not f.get("legs"):
        return {}
    media = f.get("media") or [{"id": "efectivo", "name": "Efectivo", "type": 0}]
    cur = f.get("currency", "COP")
    areas, legs = {}, []
    for lg in f["legs"]:
        pairs = [(lg["from"], lg["to"])] + ([(lg["to"], lg["from"])] if lg.get("both", True) else [])
        for a, b in pairs:
            areas[a] = areas[b] = True
            legs.append({"leg_group_id": f"{lg.get('network', 'all')}-{a}-{b}", "network_id": lg.get("network", ""),
                         "from_area_id": a, "to_area_id": b, "fare_product_id": lg["product"]})
    out = {
        "networks.txt": table([{"network_id": n["id"], "network_name": n.get("name", "")} for n in f.get("networks", [])],
                              ["network_id", "network_name"]),
        "route_networks.txt": table(route_networks, ["network_id", "route_id"]),
        "areas.txt": table([{"area_id": s, "area_name": stops[s]["name"]} for s in areas], ["area_id", "area_name"]),
        "stop_areas.txt": table([{"area_id": s, "stop_id": s} for s in areas], ["area_id", "stop_id"]),
        "fare_media.txt": table([{"fare_media_id": m["id"], "fare_media_name": m.get("name", ""),
                                  "fare_media_type": m.get("type", 0)} for m in media],
                                ["fare_media_id", "fare_media_name", "fare_media_type"]),
        "fare_products.txt": table([{"fare_product_id": p["id"], "fare_product_name": p.get("name", ""),
                                     "fare_media_id": p.get("media", media[0]["id"]),
                                     "amount": f"{p['amount']:.2f}", "currency": p.get("currency", cur)}
                                    for p in f["products"]],
                                   ["fare_product_id", "fare_product_name", "fare_media_id", "amount", "currency"]),
        "fare_leg_rules.txt": table(legs, ["leg_group_id", "network_id", "from_area_id", "to_area_id", "fare_product_id"]),
    }
    if not f.get("networks"):
        del out["networks.txt"], out["route_networks.txt"]
    return out


def build(cfg, stops, out_dir):
    a = cfg["agency"]
    agency_id = cfg["slug"]
    start = str(cfg.get("valid_from") or dt.date.today().strftime("%Y%m%d")).replace("-", "")
    end = str(cfg.get("valid_until") or (dt.date.today() + dt.timedelta(days=365)).strftime("%Y%m%d")).replace("-", "")
    t = {k: [] for k in ("routes", "trips", "stop_times", "calendar", "frequencies", "route_networks")}
    used, shapes, route_services = set(), {}, {}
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
        if r.get("network"):
            t["route_networks"].append({"network_id": r["network"], "route_id": r["id"]})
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
        route_services[r["id"]] = {"holiday_as": r.get("holiday_as", cfg.get("holiday_as")), "sids": {}}
        for j, sv in enumerate(r["service"]):
            sid = service_id(r["id"], sv["days"])
            route_services[r["id"]]["sids"][sid] = sv["days"]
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
                headway = sv.get("frequency") and sv.get("exact_times") is False
                if headway:
                    # headway-based service (frequencies.txt, exact_times=0): one template trip per direction
                    wins = [sv["frequency"]] if isinstance(sv["frequency"], dict) else sv["frequency"]
                    deps = [wins[0]["start"]]
                elif direction == 1 and sv.get("return_departures"):
                    deps = sv["return_departures"]
                else:
                    deps = expand_departures(sv)
                for n, dep in enumerate(deps):
                    if headway:
                        tid = f"{r['id']}_{direction}_{j}_{n}"
                        for k, w in enumerate(wins):
                            w_end = to_minutes(w["end"]) + (1 if k == len(wins) - 1 else 0)   # last window: include its end
                            t["frequencies"].append({"trip_id": tid, "start_time": hhmmss(to_minutes(w["start"])),
                                                     "end_time": hhmmss(w_end), "headway_secs": w["headway_min"] * 60,
                                                     "exact_times": 0})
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
    t["calendar"], t["calendar_dates"] = calendar_tables(route_services, start, end)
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
    if t["frequencies"]:
        files["frequencies.txt"] = table(t["frequencies"], ["trip_id", "start_time", "end_time", "headway_secs", "exact_times"])
    files.update(fare_tables(cfg, stops, t["route_networks"]))
    if t["calendar_dates"]:
        files["calendar_dates.txt"] = table(t["calendar_dates"], ["service_id", "date", "exception_type"])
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
