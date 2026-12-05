# colombia-intercity-gtfs

GTFS feeds for Colombian intercity bus operators that are not on redBus or Pinbus.
One folder per operator; every operator gets its own feed.

- Operators index: [ColombiaTransit/colombia-operators](https://github.com/ColombiaTransit/colombia-operators) (`data/operators.csv`)
- Stops: [ColombiaTransit/colombia-stops](https://github.com/ColombiaTransit/colombia-stops) (`data/stops.csv`, stop ids `COxxxxxx`)
- Feeds (after the first build on `main`): `https://colombiatransit.github.io/colombia-intercity-gtfs/feeds/<slug>.zip`, list in `feeds/index.json`

## Layout

```
operators/<slug>/operator.yaml   one file per operator
scripts/build.py                 validate + build feeds into dist/
scripts/gtfslib.py               stops loader and validation
scripts/segments.py              road times between stops (GraphHopper) -> segments.csv
scripts/overpass_lookup.py       find places / municipality via the org Overpass server
docs/stops-todo.md               stops still to look up properly
scripts/merge.py                 merges all feeds into one (workflow release)
scripts/scrapers/<operator>.py   scrapers for operators with an online ticket search (workflow scrape-<operator>)
tests/fixtures/ejemplo/          fictional operator to test the build
```

## operator.yaml

```yaml
agency:
  name: Cootracero
  url: https://www.cootracero.com/
  phone: "+57 321 222 8585"
  timezone: America/Bogota
status: timetable          # or routes-only (validated, no feed built)
valid_from: 2027-01-01     # optional, default today
valid_until: 2027-12-31    # optional, default today + 1 year
sources:
  - where the data came from, with date
routes:
  - id: duitama-floresta
    long_name: Duitama - Floresta      # optional, default first - last stop
    stops: [CO002304, CO002188]        # colombia-stops ids, in order
    run_times: [0, 50]                 # minutes from the first stop; null = estimate
                                       # from distance (exported with timepoint=0)
    bidirectional: true                # default true: a return trip is generated
    return_stops: [...]                # optional, if the return trip uses other stops
    return_run_times: [...]            # optional, default: all estimated
    service:
      - days: [mon, tue, wed, thu, fri, sat]
        departures: ["06:00", "08:00"]
        return_departures: ["07:00"]   # optional, default = departures
      - days: [sun]
        direction: outbound            # both (default) | outbound | return
        frequency:                     # expanded into departures, end inclusive
          - {start: "06:00", end: "12:00", headway_min: 20}
          - {start: "12:30", end: "18:00", headway_min: 30}
```

Terminals without coordinates take the coordinates of their parent city.

### Optional: headway-based service, fares, via points

```yaml
via:                                   # GraphHopper via points per stop pair (keep a leg on the right road)
  CO001362>CO001433: [[6.21084, -75.38347], [6.25993, -75.43706]]
fares:                                 # GTFS Fares v2 (networks, areas, fare_media, products, leg rules)
  currency: COP
  networks: [{id: bus, name: Bus y microbús}]
  products: [{id: bus-13000, name: Pasaje, amount: 13000}]
  legs:                                # priced on first and last stop of a leg; both directions unless both: false
    - {network: bus, from: CO001362, to: CO001433, product: bus-13000}
routes:
  - id: rionegro-norte
    network: bus                       # route_networks.txt
    service:
      - days: [mon, tue, wed, thu, fri]
        exact_times: false             # headway-based: frequencies.txt instead of individual departures
        frequency:                     # windows are end-exclusive, except the last one
          - {start: "05:00", end: "08:30", headway_min: 7}
          - {start: "08:30", end: "22:00", headway_min: 15}
```

Each stop used in a fare leg becomes a fare area (`area_id` = stop_id); the default fare medium is cash.

### Holidays (festivos) and puentes

Colombian holidays come from the Python `holidays` package (`holidays.Colombia`). Per route:

- `holiday_as: sun` (on the operator or a route): on a holiday the Sunday services run instead of
  the regular ones ("domingos y festivos"). Without it, holidays follow the normal weekday timetable.
- `days: [holiday]`: a service that runs only on holidays (replaces the regular services that day).
- `days: [puente_sat]`, `[puente_sun]`, `[puente_mon]`, `[puente_tue]`: services for the long weekend
  around a holiday moved to Monday (Ley Emiliani): Saturday and Sunday before, the holiday Monday
  and the Tuesday after. On those days they replace the route's regular services.

Weekday services go to `calendar.txt`, the exceptions to `calendar_dates.txt`.

A `null` last run time means the whole trip time is unknown: it is then taken from the
GraphHopper segments (required). Unknown intermediate times (`null` in `run_times`) are spread over the known times in proportion
to road travel time from `operators/<slug>/segments.csv`, or straight-line distance if that file
has no entry. Fill it with the *segments* workflow (Actions → segments → run on the operator's
branch), which asks the org GraphHopper server (`GRAPHHOPPER_URL`) for each pair of consecutive
stops and commits the result, including the road geometry (encoded polyline). The build
joins those geometries into `shapes.txt` (one shape per route and direction) with
`shape_dist_traveled` in metres; a direction with a missing leg gets no shape.

## Build

```sh
pip install -r requirements.txt
python scripts/build.py --all                 # downloads stops.csv from colombia-stops
STOPS_CSV=../colombia-stops/data/stops.csv python scripts/build.py cootracero
```

CI (`.github/workflows/build.yml`) builds changed operators on pull requests and everything on `main`,
runs the MobilityData GTFS validator, and publishes feeds and validation reports to GitHub Pages.

## Merged feed

The workflow `release` builds every operator feed, merges them into one feed (`scripts/merge.py`) and
validates it. Each stop is written once, and route, service, trip and shape ids get the operator slug
as a prefix (`autofusa:ibague-alpujarra`). The feed is published as a GitHub release whenever its
content changes. The latest version is always at
https://github.com/ColombiaTransit/colombia-intercity-gtfs/releases/latest/download/colombia-intercity-gtfs.zip
