# Stops to check

Stops whose position is a guess (OSM place point, city centre or unconfirmed office) or that
are still missing. To fix later by looking them up properly (Street View, operator, OSM);
the fixes go into colombia-stops.

## Position not on the road / not the real stopping place

| stop_id | Name | Operator(s) | Problem |
|---|---|---|---|
| CO002845 | Pontezuela | Transunidos | OSM vereda point, 121 m from the route (validator: stop_too_far_from_shape) |
| CO002867 | Valencia (San Sebastián) | Coomotoristas del Cauca | OSM hamlet point, 110 m from the route |
| CO002866 | Santiago (San Sebastián) | Coomotoristas del Cauca | OSM village point, 91 m from the route |
| CO002885 | Santa Elena (Medellín) | Flota Rionegro | OSM village point, 161 m from the route (park vs. road stop) |
| CO000205 | La Quiebra | Transportes Cisneros Entrerríos | OSM locality point, 170 m from the route; is the "vía La Quiebra" road really through this place? |
| CO002874 | Berlinas La 18 (Santa Marta) | Berlinastur | Assumed to be the OSM "Berlinas del Fonce" station; marked NAKIJKEN |
| CO001394 | Terminal de Yarumal | Yameya | Legacy coordinate = town centre; real terminal unknown |
| CO001840 | Terminal de Popayán | Coomotoristas del Cauca | Legacy coordinate = city centre |
| CO001587 | Terminal de Manizales | Cootransnorte | Legacy coordinate = city centre |
| CO001495 | Terminal de Donmatías | Cootransda, Yameya | Legacy coordinate = town centre |
| CO002849 | Nilo | Autos Nilo | Town centre; departure point not published |
| CO001196 | Mesones | Cootransnorte | Operator lists Padua, Delgaditas, Mesones, Letras; on the map Mesones lies between Padua and Delgaditas (wrong coordinate or wrong order?) |

## Missing stops (left out of the feeds)

| Operator | Stops |
|---|---|
| Surandina | Entrada Titiribí, La Siria, Puerto Escondido, La Sinifana, Remolinos (CO000103, no coordinate), La Habita, La Selva, La Selvita, La Comiá, La Barca de Los Pobres, Arbolitos, Sabaleticas, La Hondura, Purco, Moritos, Toritos, La Herradura, El Pedrero |
| Yameya | Río Cerón (listed by the Medellín terminal, not on Yameya's own fare list) |
| Coomotoristas del Cauca | Marmato (route "Marmato - Santiago" ends in Santiago) |

## Other doubts

- Cootransnorte Herveo - Manizales: GraphHopper gives about 3.5 h, the Manizales terminal says 2 h.
- Cootransnorte Fresno - Bogotá: GraphHopper gives 4 h 19 min, probably too short.

## Autofusa (missing in colombia-stops, trips skipped)
- Cabrera (Cundinamarca) – Bogotá 04:20, 06:30, 11:00
- Venecia (Cundinamarca) – Bogotá 04:20, 06:30, 11:00 (same departures as Cabrera, probably one route)
- Pandi (Cundinamarca) – Bogotá 05:30, 14:00, 16:00 (same departures as Icononzo)
- Banqueo (Autofusa destination id 506) – no online departures found; unknown place
Add the ids to operators/autofusa/places.csv and run scrape-autofusa with scrape=false.

## Cootransrío (Riosucio)
- Km 41 (Riosucio - Manizales, about 1 h from Riosucio) - not in colombia-stops
- La Manuela (CO000799, Caldas) - city without coordinates

## Terminal de Montería destinations (Tucurá and others) not in colombia-stops
- San Bernardo del Viento (Córdoba) - Tucurá, Sotracor, Expreviensa hourly via Lorica
- Arache (Chimá), Chimá, Caramelo, La Manta, Las Palomas, Morindó, Nueva Lucía, Puerto Escondido,
  Santafé de Ralito, Villanueva (Córdoba) - Tucurá village routes, 1-3 times a day
- El Carito, Mata de Caña, Palo de Agua (Lorica road) - every 7 min with the Lorica buses
- San José de Uré, San Pedro de Urabá - destinations at the terminal without details

