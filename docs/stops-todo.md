# Stops to check

Stops whose position is a guess (OSM place point, city centre or unconfirmed office) or that
are still missing. To fix later by looking them up properly (Street View, operator, OSM);
the fixes go into colombia-stops.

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

