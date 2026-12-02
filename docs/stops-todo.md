# Stops to check

Stops whose position is a guess (OSM place point, city centre or unconfirmed office) or that
are still missing. To fix later by looking them up properly (Street View, operator, OSM);
the fixes go into colombia-stops.

## Missing stops (left out of the feeds)

| Operator | Stops |
|---|---|
| Surandina | Entrada Titiribí, La Siria, Puerto Escondido, La Sinifana, Remolinos (CO000103, no coordinate), La Habita, La Selva, La Selvita, La Comiá, La Barca de Los Pobres, Arbolitos, Sabaleticas, La Hondura, Purco, Moritos, Toritos, La Herradura, El Pedrero |

## Other doubts

- Cootransnorte Herveo - Manizales: GraphHopper gives about 3.5 h, the Manizales terminal says 2 h.
- Cootransnorte Fresno - Bogotá: GraphHopper gives 4 h 19 min, probably too short.

## Not found / left out
- Autofusa: Banqueo (destination id 506) - unknown place, no online departures
- Yameya: Río Cerón - listed by the Medellín terminal between La Cabaña and Don Matías; probably at or
  near Riogrande, left out (decided 2026-12-02)

## Position uncertain (village point, exact stop unknown)
- CO002905 La Manta (Montería), CO002906 Caramelo (Tierralta), CO002907 Santa Fe de Ralito (Tierralta),
  CO002908 Villanueva (Valencia, Córdoba) - added in colombia-stops add/monteria-places
- Valencia (Córdoba) itself is not in colombia-stops (parent of Villanueva)
- CO002916 Marmato (San Sebastián, Cauca) - position from a Facebook page, not on the OSM map
