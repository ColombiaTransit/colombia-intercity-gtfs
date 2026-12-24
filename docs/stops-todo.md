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

## Existing stops used by operators added 2026-12-05, position not yet checked (verified=0)
Timetable feeds:
- Expreso Comuneros: Terminal Satélite Norte CO002034 (legacy), Terminal de Zipaquirá CO002379 (legacy)
- Expreso Pradera: Terminal de Cali CO001591 (legacy), Palmira CO001272 (legacy), Pradera CO001212 (osm), Florida CO002888 (osm)
- Lusitania: Silos CO000956 (osm), Mutiscua CO000951 (osm), Sabana de Torres CO002648 (photon; parque principal),
  Puerto Wilches CO001153 (legacy; parque principal), San Pablo CO002720 (photon; muelle principal),
  San Alberto CO002652 (photon; Cra 2 #2-66)
- Sonar: Terminal de La Ceja CO001490 (osm), Sonsón CO000043 (osm), Argelia CO000063 (osm), Abejorral CO000004 (osm)
- Cambia: Terminal Riosucio CO002586 (osm), Anserma CO002499 (osm), Risaralda (Caldas) CO000782 (osm)
- Coointur: Terminal de Montería CO002236 (legacy), Terminal de Arboletes CO001441 (legacy), Terminal de Turbo
  CO001415 (legacy), Terminal de Apartadó CO001443 (legacy), Terminal de Chigorodó CO001423 (legacy),
  Belén de Bajirá CO002492 (osm)
- Coomutran: Caldas (Antioquia) CO000067 (osm; taquilla Caldas)
- Cootrabe: Abejorral CO000004 (osm)
- Cootracaime: Terminal de Cajamarca CO001761 (legacy = town centre; taquilla Cl 7 No 6-41), Terminal de Ibagué CO002028 (legacy)
Routes-only:
- Flota Boyacá: Terminal Satélite Norte CO002034, Terminal de Vélez CO001790 (legacy), Otanche CO000405, Muzo CO000402,
  Terminal de Chiquinquirá CO002159 (legacy), Albania (Santander) CO000114
- Flota Guaitara: Terminal de Pasto CO001571, Terminal de Cali CO001591, Terminal de Tumaco CO001767,
  Terminal de Ipiales CO001839 (all legacy), Túquerres CO001884 (osm)
- Velosiba: Sibaté CO000899 (osm), Terminal del Sur Bogotá CO002033 (legacy)
- Autolujo: Palestina CO000762, Irra CO000777, Supía CO000784 (osm)
- Comultrasim: Terminal de Chiquinquirá CO002159 (legacy), San Miguel de Sema CO000590 (osm), Susa CO002972 (osm, new)
- Cooncor: Concordia CO002505 (osm; parque principal)
- Cootralíbano (new from OSM): Villahermosa CO002973, Convenio CO002974, Padilla CO002975, La Sierra CO002976;
  existing unchecked: Líbano CO001013 (osm; office Calle 8 No 8-85), Lérida CO001178 (osm), Venadillo CO001177 (osm);
  not located: Cruce Armero, Palobayo
- Cootranscaguán: taquilla San Vicente del Caguán CO002979 (APPROXIMATE: town OSM node; real address Tv 4 #6-41,
  Barrio Puerto Redondo), La Macarena CO002977 (osm), Puerto Cachicamo CO002978 (osm), Terminal de Neiva CO002097 (legacy);
  not located: El Rubí ruta veredal (Puerto Lozada, Marimbas 1/2, La Victoria, Rubictoria, El Rubí)
- Cootransandina: Terminal de Andes CO001302 (legacy)
- Cootransariari: Terminal de Granada CO002090 (legacy), Lejanías CO002041 (legacy), Mesetas CO002053 (legacy),
  Vista Hermosa CO002046 (redbus), Acacías CO001293 (legacy), Puerto Lleras CO002129 (photon)
- Coovictoria (new from OSM): La Victoria (Valle) CO002980, Coovictoria La Victoria CO002981, Coovictoria Cartago CO002982
- Cootranszipa / Cootransvilla (routes-only): Gachancipá CO000864, Cogua CO000844, Tocancipá CO000857 (osm; terminal
  records without coordinates), Soacha CO002306 (legacy), La Mesa CO001968 (legacy), Anapoima CO001292, Anolaima CO001370,
  Apulo CO001744 (legacy); Capellanía (Cajicá) not in colombia-stops
- Atransec members (new from OSM): Pueblo Rico CO002983, Viterbo CO002984, Asia CO002985, La Marina CO002986,
  Playa Rica CO002987; not located: Puerto Royal, Acapulco (Pereira - Viterbo road)
- New from OSM: Ortega CO003030 (Expreso La Orteguna), Cunday CO003031 (Cootransgirardot)
- La Belencita / Cooptransoriente: town centres of Gramalote CO000946, Lourdes CO000950, Chinácota CO000626 and
  El Zulia CO000685 (osm; the terminal records there have no coordinates)
- Santuario CO001144 (osm), Terminal de Santuario CO001810 and Terminal de Cerritos CO002109 have no coordinates
