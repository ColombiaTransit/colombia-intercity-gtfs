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
        rt = r.get("run_times")
        known = [x for x in (rt or []) if x is not None]
        if (not rt or len(rt) != len(seq) or rt[0] != 0 or rt[-1] is None
                or any(b < a for a, b in zip(known, known[1:]))):
            e.append(f"{where}: run_times must start at 0, end with a number, be non-decreasing "
                     "and match the number of stops (null = estimate from distance)")
        svc = r.get("service") or []
        if not svc:
            e.append(f"{where}: service is required when status is timetable")
        for j, sv in enumerate(svc):
            sw = f"{where}.service[{j}]"
            days = sv.get("days") or []
            if not days or any(d not in DAYS for d in days):
                e.append(f"{sw}: days must be a non-empty subset of {DAYS}")
            deps, freq = sv.get("departures"), sv.get("frequency")
            if bool(deps) == bool(freq):
                e.append(f"{sw}: give exactly one of departures or frequency")
            for t in deps or []:
                if not TIME_RE.match(str(t)):
                    e.append(f"{sw}: bad time {t!r} (use HH:MM)")
            if freq:
                for k in ("start", "end"):
                    if not TIME_RE.match(str(freq.get(k, ""))):
                        e.append(f"{sw}: frequency.{k} must be HH:MM")
                if not isinstance(freq.get("headway_min"), int) or freq["headway_min"] <= 0:
                    e.append(f"{sw}: frequency.headway_min must be a positive integer")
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
