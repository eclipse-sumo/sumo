---
title: GTFS
---

# Introduction

[The General Transit Feed Specification](https://developers.google.com/transit/gtfs) defines a common format
for public transportation schedules and associated geographic information. The tools described here
facilitate the import of schedules (and also routes to a limited degree) into SUMO. They require the installation
of the pandas library. For best performance it is recommended to use at least pandas 2.0.

See also the [GTFS tutorial](../../Tutorials/GTFS.md).

# gtfs2pt.py

This tool is the main script to import public transport from GTFS. Depending on
the input files available, you can import the routes by:

- searching for the fastest path between stops. This option only needs as input
the sumo network and the GTFS files: routes.txt, stops.txt, stop_times.txt,
trips.txt, calendar.txt and calendar_dates.txt.

- importing the route paths from OSM. For this you also need the GTFS file
shapes.txt and the public transport line definitions from OSM (see [ptLines output](../../Networks/Further_Outputs.md#public_transport_lines)).

- importing the candidate stops from OSM (or anywhere else). This guides selection of stop locations whereas the routes will be built be fastest-path search.

The minimal call is:

```
python tools/import/gtfs/gtfs2pt.py --network <net-file> --gtfs <gtfs-data-file> --date <YYYYMMDD>
```

or for the option with OSM routes:

```
python tools/import/gtfs/gtfs2pt.py --network <net-file> --gtfs <gtfs-data-file> --date <YYYYMMDD> --osm-routes <ptlines-file>
```

If OSM routes or shapes are not available, it helps to load a file with candidate stopping locations (i.e. from importing OSM with option **--ptstop-output**).
Whenever a GTFS-coordinate has nearby stops, all of them will be considered as candidates instead of using all edges within range. This greatly speeds up the importer.

```
python tools/import/gtfs/gtfs2pt.py --network <net-file> --gtfs <gtfs-data-file> --date <YYYYMMDD> --stops <ptstop-file>
```


In either case you can use the **--modes** option that allows to select which public transport
modes should be imported (bus, tram, train, subway and/or ferry). As default all modes are imported.

As output an additional file (.add.xml) containing the stops and a route file
(.rou.xml) containing the vehicle definitions are created. If the option **--osm-routes**
was not given, the additional file also contains the static routes.
In order to obtain vehicle definitions sorted by departure time, the option **--sort** has to be provided.

If the option **--osm-routes** was used, an extra file "gtfs_missing.xml"
that contains the elements (stops and ptLines) of GTFS that could not be imported
is generated. The given routes from OSM may have connectivity problems, which can
be repaired with the **--repair** option. When this option is enabled and by the
repair some warnings and errors occurs, these are written in a new output file
"invalid_osm_routes.txt".

Pass a comma-separated list to **--gtfs** to import several feeds for the same date. The importer evaluates service IDs within each feed and preserves IDs that are unique across the imported data. It distinguishes conflicting IDs with feed-order prefixes such as `feed1.` and `feed2.`, or `feed1#1.` when a prefixed ID already exists in an input feed. When stop merging, route mapping, or trip filtering leaves a single emitted object for an original ID, the simulation output restores the unprefixed ID. The optional merged CSV retains qualified IDs for reimport.

If the option **--write-terminals** is set, then each vehicle will also record `<param>` elements that describe the terminal stop names and terminal depart/arrival times. This may be useful if the GTFS data has a scope that is larger than the loaded network.

When a GTFS archive includes `vehicle_category_id` values in `routes.txt`, `trips.txt`, or `stop_times.txt`, `gtfs2pt.py` assigns a dedicated `<vType>` identifier to each categorized vehicle. When the optional `vehicle_categories.txt` and `vehicle_couplings.txt` extension files are present, `gtfs2pt.py` also populates `personCapacity` and `gtfs.vehicle_category_name` parameters in the generated `--vtype-output` file to support category-specific passenger capacities and train dynamics.

Use **--infer-vehicle-categories** to fill missing route categories from supported [extended GTFS route types](https://developers.google.com/transit/gtfs/reference/extended-route-types) and service names such as `ICE`, `RB`, `Express`, or `BRT`. The importer preserves category IDs provided by the feed and still applies trip and stop overrides. Inferred categories identify services, so they leave passenger capacity unspecified.

## GTFS shape preferences

To favor roads or tracks described by `shapes.txt` in a GTFS archive, set **--shape-priority-factor** above `1`. For example, a factor of `2` halves the routing cost of network edges matched to the trip's shape. The importer still chooses a connected route between the stops and can use other edges. Trips without a usable shape use ordinary routing. Shape preferences are available with the fastest-path importer, including when it uses candidate stops from **--stops**. If usable shapes are present, the importer uses its Python router so it can assign different costs to the same edge for different trips.

## known stop locations

Running time and mapping quality depends on testing the right candidate edges for placing stops and building up the route.
If some or all stops are known (i.e. from importing an OSM network with netconvert option **--ptstop-output** then these stops can be used as candidate locations by setting option **--stops** 
This can greatly speed up search as it restricts candidates to all loaded stops within option **--radius** (default 150m) of the stop coordinate. If no loaded candidates exist, then all edges with suitable permissions are considered.

!!! note
    When obtaining stops from **--ptstop-output** the option **--ptline-output** should be set as well because this improves the OSM based stop-to-edge mapping if the OSM stop locations are themselves ambiguous.


# gtfs2fcd.py

This is a helper script which converts the stop sequences found in GTFS data into SUMO's FCD format and
optionally also in GPS tracks for further processing. It is used by the script gtfs2pt.py.

The minimal call is:

```
python tools/import/gtfs/gtfs2fcd.py --gtfs <gtfs-data-file> --date <YYYYMMDD>
```

# gtfs2osm.py

This helper script contains the necessary functions to import public transport
from GTFS and OSM. It is used by the script gtfs2pt.py when the **--osm-routes** option is given.

# inferVehicleCategories.py

This tool writes inferred category IDs and definitions to `routes.txt` and `vehicle_categories.txt` in a GTFS archive. It uses the same inference rules as `gtfs2pt.py --infer-vehicle-categories`.

```sh
python tools/import/gtfs/inferVehicleCategories.py --gtfs <input.zip> --output-file <output.zip>
```
