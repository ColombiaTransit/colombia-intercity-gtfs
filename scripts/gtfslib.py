"""Shared helpers: operator config loading, stops lookup and validation."""
import csv
import io
import os
import re
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OPERATORS_DIR = ROOT / "operators"
STOPS_URL = os.environ.get(
    "STOPS_URL",
    "https://raw.githubusercontent.com/ColombiaTransit/colombia-stops/main/data/stops.csv",
)
STOPS_CACHE = ROOT / ".cache" / "stops.csv"

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SPECIAL_DAYS = ["holiday", "puente_sat", "puente_sun", "puente_mon", "puente_tue"]
TIME_RE = re.compile(r"^\d{1,2}:\d{2}$")
STATUSES = {"routes-only", "timetable"}


def load_stops(path=None):
    """Return {stop_id: row} from colombia-stops. Uses STOPS_CSV, a local cache, or downloads STOPS_URL."""
    path = path or os.environ.get("STOPS_CSV")
    if path:
        text = Path(path).read_text(encoding="utf-8")
    elif STOPS_CACHE.exists():
        text = STOPS_CACHE.read_text(encoding="utf-8")
    else:
        with urllib.request.urlopen(STOPS_URL, timeout=60) as r:
            text = r.read().decode("utf-8")
        STOPS_CACHE.parent.mkdir(exist_ok=True)
        STOPS_CACHE.write_text(text, encoding="utf-8")
    stops = {r["stop_id"]: r for r in csv.DictReader(io.StringIO(text))}
    # Terminals without coordinates inherit their parent city's coordinates.
    for s in stops.values():
        if not (s.get("lat") and s.get("lon")) and s.get("parent_id") in stops:
            p = stops[s["parent_id"]]
            if p.get("lat") and p.get("lon"):
                s["lat"], s["lon"] = p["lat"], p["lon"]
                s["coord_source"] = "parent:" + p["stop_id"]
    return stops


def operator_slugs():
    return sorted(p.parent.name for p in OPERATORS_DIR.glob("*/operator.yaml"))


def load_operator(slug_or_path):
    p = Path(slug_or_path)
    if not p.suffix:
        p = OPERATORS_DIR / slug_or_path / "operator.yaml"
    cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    cfg["_path"] = p
    cfg.setdefault("slug", p.parent.name)
    return cfg


def to_minutes(t):
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def validate(cfg, stops):
    """Return a list of error strings (empty list = valid)."""
    e = []
    a = cfg.get("agency") or {}
    for k in ("name", "url", "timezone"):
        if not a.get(k):
            e.append(f"agency.{k} is required")
    for where, ha in [("holiday_as", cfg.get("holiday_as"))] + [(f"routes[{i}].holiday_as", r.get("holiday_as")) for i, r in enumerate(cfg.get("routes") or [])]:
        if ha is not None and ha not in DAYS:
            e.append(f"{where} must be one of {DAYS}")
    if cfg.get("status") not in STATUSES:
        e.append(f"status must be one of {sorted(STATUSES)}")
    routes = cfg.get("routes") or []
    if not routes:
        e.append("at least one route is required")
    ids = set()
    for i, r in enumerate(routes):
        where = f"routes[{i}] ({r.get('id', '?')})"
        if not r.get("id"):
            e.append(f"{where}: id is required")
        elif r["id"] in ids:
            e.append(f"{where}: duplicate id")
        ids.add(r.get("id"))
        seq = r.get("stops") or []
        if len(seq) < 2:
            e.append(f"{where}: needs at least 2 stops")
        for s in seq:
            if s not in stops:
                e.append(f"{where}: unknown stop_id {s}")
            elif not (stops[s].get("lat") and stops[s].get("lon")):
                e.append(f"{where}: stop {s} has no coordinates (not even via parent)")
        if cfg.get("status") != "timetable":
            continue
        for key, sq in (("run_times", seq), ("return_run_times", r.get("return_stops"))):
            rt = r.get(key)
            if rt is None:
                if key == "run_times":
                    e.append(f"{where}: run_times is required when status is timetable")
                continue
            known = [x for x in rt if x is not None]
            if len(rt) != len(sq or []) or rt[0] != 0 or any(y < x for x, y in zip(known, known[1:])):
                e.append(f"{where}: {key} must start at 0, be non-decreasing and match the number of stops "
                         "(null = estimate; a null last value needs segments.csv)")
        rs = r.get("return_stops")
        if rs is not None:
            if not r.get("bidirectional", True):
                e.append(f"{where}: return_stops given but bidirectional is false")
            for s in rs:
                if s not in stops:
                    e.append(f"{where}: unknown stop_id {s} in return_stops")
        svc = r.get("service") or []
        if not svc:
            e.append(f"{where}: service is required when status is timetable")
        for j, sv in enumerate(svc):
            sw = f"{where}.service[{j}]"
            days = sv.get("days") or []
            if not days or any(d not in DAYS + SPECIAL_DAYS for d in days):
                e.append(f"{sw}: days must be a non-empty subset of {DAYS + SPECIAL_DAYS}")
            elif any(d in DAYS for d in days) and any(d in SPECIAL_DAYS for d in days):
                e.append(f"{sw}: do not mix weekdays and {SPECIAL_DAYS} in one service")
            if sv.get("direction", "both") not in ("both", "outbound", "return"):
                e.append(f"{sw}: direction must be both, outbound or return")
            if sv.get("direction") == "return" and not r.get("bidirectional", True):
                e.append(f"{sw}: direction return on a one-way route")
            if sv.get("exact_times") is False and (not sv.get("frequency") or sv.get("return_departures")):
                e.append(f"{sw}: exact_times: false needs frequency (and no return_departures)")
            deps, freq = sv.get("departures"), sv.get("frequency")
            if bool(deps) == bool(freq):
                e.append(f"{sw}: give exactly one of departures or frequency")
            for t in (deps or []) + (sv.get("return_departures") or []):
                if not TIME_RE.match(str(t)):
                    e.append(f"{sw}: bad time {t!r} (use HH:MM)")
            for f in ([freq] if isinstance(freq, dict) else freq or []):
                for k in ("start", "end"):
                    if not TIME_RE.match(str(f.get(k, ""))):
                        e.append(f"{sw}: frequency.{k} must be HH:MM")
                if not isinstance(f.get("headway_min"), int) or f["headway_min"] <= 0:
                    e.append(f"{sw}: frequency.headway_min must be a positive integer")
    f = cfg.get("fares")
    if f and not f.get("legs"):
        e.append("fares: needs legs (Fares v2); informational fare tables go under fares_info")
    if f:
        nets = {n["id"] for n in f.get("networks", [])}
        prods = {p["id"] for p in f.get("products", [])}
        for i, r in enumerate(routes):
            if r.get("network") and r["network"] not in nets:
                e.append(f"routes[{i}]: network {r['network']} not in fares.networks")
        for k, lg in enumerate(f.get("legs", [])):
            for s in (lg.get("from"), lg.get("to")):
                if s not in stops:
                    e.append(f"fares.legs[{k}]: unknown stop_id {s}")
            if lg.get("product") not in prods:
                e.append(f"fares.legs[{k}]: unknown product {lg.get('product')}")
            if lg.get("network") and lg["network"] not in nets:
                e.append(f"fares.legs[{k}]: unknown network {lg['network']}")
    for key in (cfg.get("via") or {}):
        a, _, b = key.partition(">")
        if a not in stops or b not in stops:
            e.append(f"via: key {key!r} must be FROM_STOP>TO_STOP")
    return e


def haversine_km(a, b):
    from math import asin, cos, radians, sin, sqrt
    la1, lo1, la2, lo2 = map(radians, (float(a["lat"]), float(a["lon"]), float(b["lat"]), float(b["lon"])))
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def read_segments(slug):
    """{(from_stop, to_stop): time_s} from operators/<slug>/segments.csv (GraphHopper), if present."""
    p = OPERATORS_DIR / slug / "segments.csv"
    if not p.exists():
        return {}
    with open(p, newline="", encoding="utf-8") as f:
        return {(r["from_stop"], r["to_stop"]): float(r["time_s"]) for r in csv.DictReader(f)}


def fill_run_times(seq, rt, stops, segments=None):
    """Replace null run_times by interpolation between known times, weighted by road travel time
    (segments.csv from GraphHopper) or, if a segment is missing there, by straight-line distance.
    Returns (minutes list, exact flags)."""
    segments = segments or {}
    out, exact = list(rt), [x is not None for x in rt]
    if out[-1] is None:
        legs = list(zip(seq, seq[1:]))
        missing = [l for l in legs if l not in segments]
        if missing:
            raise ValueError(f"last run time unknown and no segments for {missing} (run the segments workflow)")
        known = max(k for k, x in enumerate(out) if x is not None)
        out[-1] = out[known] + round(sum(segments[l] for l in legs[known:]) / 60)
    i = 0
    while i < len(out) - 1:
        j = i + 1
        while out[j] is None:
            j += 1
        legs = list(zip(seq[i:j], seq[i + 1:j + 1]))
        if all(l in segments for l in legs):
            w = [segments[l] for l in legs]
        else:
            w = [haversine_km(stops[x], stops[y]) for x, y in legs]
        total = sum(w)
        acc = 0.0
        for k in range(i + 1, j):
            acc += w[k - i - 1]
            frac = acc / total if total else (k - i) / (j - i)
            out[k] = round(out[i] + frac * (out[j] - out[i]))
        i = j
    return out, exact


def expand_departures(spec):
    """departures list, or frequency {start,end,headway_min} (or a list of them) -> sorted HH:MM list."""
    if spec.get("departures"):
        return list(spec["departures"])
    out = []
    freq = spec["frequency"]
    for f in [freq] if isinstance(freq, dict) else freq:
        t, end = to_minutes(f["start"]), to_minutes(f["end"])
        while t <= end:
            out.append(f"{t // 60:02d}:{t % 60:02d}")
            t += f["headway_min"]
    return sorted(dict.fromkeys(out), key=to_minutes)


def decode_polyline(s, precision=5):
    pts, i, lat, lon, f = [], 0, 0, 0, 10 ** precision
    while i < len(s):
        vals = []
        for _ in range(2):
            shift = result = 0
            while True:
                b = ord(s[i]) - 63
                i += 1
                result |= (b & 0x1f) << shift
                shift += 5
                if b < 0x20:
                    break
            vals.append(~(result >> 1) if result & 1 else result >> 1)
        lat += vals[0]
        lon += vals[1]
        pts.append((lat / f, lon / f))
    return pts


def read_geometries(slug):
    """{(from_stop, to_stop): [(lat, lon), ...]} from segments.csv, where a geometry is stored."""
    p = OPERATORS_DIR / slug / "segments.csv"
    if not p.exists():
        return {}
    with open(p, newline="", encoding="utf-8") as f:
        return {(r["from_stop"], r["to_stop"]): decode_polyline(r["geometry"])
                for r in csv.DictReader(f) if r.get("geometry")}


def build_shape(seq, geoms):
    """Concatenate leg geometries for a stop sequence. Returns (points [(lat, lon, dist_m)],
    stop_dists [m per stop]) or None if a leg has no geometry."""
    legs = list(zip(seq, seq[1:]))
    if not legs or any(l not in geoms for l in legs):
        return None
    pts, stop_d, dist = [], [0.0], 0.0
    for leg in legs:
        g = geoms[leg]
        for k, (lat, lon) in enumerate(g):
            if pts and k == 0:
                continue   # first point of a leg = last point of the previous leg (same stop)
            if pts and (round(lat, 5), round(lon, 5)) == (round(pts[-1][0], 5), round(pts[-1][1], 5)):
                continue   # duplicate point (as written to shapes.txt): validator equal_shape_distance_same_coordinates
            if pts:
                dist += 1000 * haversine_km({"lat": pts[-1][0], "lon": pts[-1][1]}, {"lat": lat, "lon": lon})
            pts.append((lat, lon, dist))
        stop_d.append(dist)
    return pts, stop_d
