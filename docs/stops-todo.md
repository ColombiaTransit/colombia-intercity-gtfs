# Stops to check

Stops whose position is a guess (OSM place point, city centre or unconfirmed office) or that
are still missing. To fix later by looking them up properly (Street View, operator, OSM);
the fixes go into colombia-stops.

## Other doubts

- Cootransnorte Herveo - Manizales: the direct road Herveo - Padua is incomplete in OSM (GraphHopper detours
  36 km / 55 min); first leg fixed at 25 min, total now about 2 h 45 (terminal says 2 h). Complete the road
  in OSM, then set run_times back to null.
- Cootransnorte Fresno - Bogotá: GraphHopper gives 4 h 18 min (stops checked 2026-12-02), probably too short;
  kept for now (no source for the real travel time).

## Not found / left out
- Autofusa: Banqueo (destination id 506) - unknown place, no online departures
- Yameya: Río Cerón - listed by the Medellín terminal between La Cabaña and Don Matías; probably at or
  near Riogrande, left out (decided 2026-12-02)
- Nueva Flota Boyacá: El Mango (route "Bogotá - Muzo El Mango", beyond Muzo) and La Punta (route
  "Bogotá - Otanche La Punta", beyond Otanche) - not in OSM or colombia-stops; routes end at Muzo / Otanche
- Nueva Flota Boyacá: new places from OSM not yet checked by hand - Puente Nacional (CO002953),
  Simijaca (CO002954), Tununguá (CO002955), Buenavista Boyacá (CO002956)
- Colectivos del Café: Cartago office (Calle 10 #8-55) mapped to CO002548 "CARTAGO CENTRO" (photon POI); check
  the position. Chinchiná (CO002462) and Santa Rosa de Cabal (CO000814) are unchecked OSM points.

## New stops from OSM / estimates, added 2026-12-05, positions not yet checked
- Cootransmar: Marsella CO002957, Terminal de Marsella CO002958 (OSM bus_station)
- Lusitania: Tona CO002959, La Corcova CO002960, El Carmen (Norte de Santander) CO002961 (OSM places);
  offices Av. Quebradaseca CO002962 (approximate: Metrolínea station), Embajada Tona - Guarín CO002963 (GUESS),
  Plaza de Mercado Central Barrancabermeja CO002964 (GUESS)
- Batero: Quinchía CO002965
- Cootransbel: Belén de Umbría CO002966, Mistrató CO002967, Guática CO002968, Santa Ana (Guática) CO002969,
  La Isla CO002970, Remolinos (Viterbo) CO002971
- Cootransbel: San Antonio (origin of 2 trips via Belén) not located - left out
