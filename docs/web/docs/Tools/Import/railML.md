---
title: railML Import
---

The tools in `tools/import/railml` convert [railML 2.x infrastructure and timetables](https://www.railml.org/en/documentation-railml2) into a SUMO railway network and train demand. The combined importer builds and routes a scenario. The infrastructure and timetable importers can also run separately.

Set [SUMO_HOME](../../Basics/Basic_Computer_Skills.md#sumo_home) and make `netconvert`, `duarouter`, and `sumo` available. The infrastructure importer requires the Python package `pyproj`. Install `lxml` to enable railML schema validation. All three tools accept `--help`.

# Import a complete scenario

Use `railml_import.py` when the input files together provide infrastructure and a timetable. The importer builds the network and stops, routes the timetable, estimates preferred track directions from the first set of routes, and routes the timetable again. The resulting configuration uses the second set of routes. This workflow needs a `duarouter` build with FOX support for the parallel search used to estimate track directions.

```bash
python "$SUMO_HOME/tools/import/railml/railml_import.py" scenario.railml \
    --output-basename demo --date first --no-geo
sumo -c demo.sumocfg
```

Use [this small railML fixture](https://github.com/eclipse-sumo/sumo/blob/main/tests/tools/import/railml/importer/discard_unused_stops/input.railml) as `scenario.railml` to try the example. The example uses an abstract layout. Omit `--no-geo` to let the importer use geographic coordinates when available. List multiple input files as separate arguments for a scenario with separate infrastructure and timetable files. Their references must agree.

| File | Contents |
| --- | --- |
| `demo.sumocfg` | Simulation configuration with the first train's departure time as its begin time |
| `demo_prios.net.xml` | Network with [preferred rail directions](../../Simulation/Railways.md#routing_in_bidirectional_networks) |
| `demo2.rou.xml` | Train routes selected with the updated directions |
| `demo_stop.add.xml` | Stops and, where available, waypoint locations |
| `demo.poi.xml` | Infrastructure markers that can be loaded as an additional file for inspection |

The importer also writes the initial `demo.net.xml` and `demo.rou.xml` and retains the intermediate files from both conversion steps. Use `--discard-unused-stops` to keep only the stops referenced in the final train routes. The combined importer enables bidirectional tracks, reversals at stops, waypoints, and extra stop metadata.

# Import infrastructure and timetable separately

## Build the network

Use `railml_importInfrastructure.py` for an infrastructure-only import or to inspect the network before routing trains.

```bash
python "$SUMO_HOME/tools/import/railml/railml_importInfrastructure.py" scenario.railml \
    --output-basename infrastructure --no-geo --bidi --all-params
```

The tool writes `infrastructure.net.xml`, `infrastructure_stop.add.xml`, and `infrastructure.poi.xml`. It keeps plain XML nodes, edges, and connections, plus the stops before edge splitting, as intermediate files.

The importer converts tracks to rail edges and builds train stops from cross sections that reference an operational control point (OCP) of type `station` or `stoppingPoint`. Use `--waypoints` to include block posts. The default stop length is 200 m. Set `--stop-length` to use another default. The forward stop ID is `track@ocp` and the reverse stop ID is `-track@ocp`.

The importer uses geographic track mappings when it detects them. For an abstract layout it uses the supplied `trackVis` diagram if available or constructs a layout from track topology and positions. Use `--no-geo` to select the abstract layout and `--scale` to scale it. Options such as `--no-signals`, `--no-crossings`, and `--no-speedchanges` control where tracks are split.

## Build train demand

Use `railml_importTimetable.py` to generate trips. Pass `--write-routes` to run [duarouter](../../duarouter.md) and write complete routes. This option requires the network and the stops file.

```bash
python "$SUMO_HOME/tools/import/railml/railml_importTimetable.py" scenario.railml \
    --net-file infrastructure.net.xml --stop-files infrastructure_stop.add.xml \
    --date first --write-routes --output-file trains.rou.xml
sumo -n infrastructure.net.xml -a infrastructure_stop.add.xml -r trains.rou.xml
```

With `--write-routes`, `trains.trips.xml` contains the intermediate trips and `trains.rou.xml` contains the routed trains. Without it, `--output-file` receives trips. A timetable in a separate file must still be supplied together with the file that defines its referenced OCPs.

The importer preserves scheduled stops marked as non-commercial (`commercial="false"`). It disables passenger boarding and alighting at these stops. Passenger requests do not control whether the train stops there.

Select the service day explicitly with `--date`. The combined importer defaults to `first`.

| Date value | Selected days |
| --- | --- |
| `first` | First day in the timetable validity period |
| `firstWeek` | First seven days, bounded by the end of timetable validity |
| `all` | All days in the timetable validity period |
| `YYYYMMDD` | One calendar date |
| `YYYYMMDD-YYYYMMDD` | Inclusive date range |

The importer checks each train's operating periods for the selected days. If the selection spans several days, it appends the service date to each train ID and writes times relative to the first selected day.

The timetable importer uses the OCP, track references, track codes or names, and route costs to select stops. Use `--ignore-trackinfo` to choose tracks without the timetable's track name or code hints. Use `--debug-train` with a train ID to inspect the stop candidates and costs. Review warnings for missing routes or travel times that exceed the available scheduled time. Use `--add-jumps` when the intended model allows trains to jump between stops across gaps in the network. With `--waypoints`, the importer retains passing points. Use `--enforce-waypoint-time` to make trains wait until their scheduled passing time.

## Rolling-stock formations

Supply referenced rolling-stock definitions in the timetable file or in a separate railML input. The importer uses the train's first active section to build its vehicle type. For length, maximum speed, and mass it uses supplied timetable formation values first, then formation attributes, then the constituent vehicles and their counts. The lowest declared constituent speed limits the calculated formation speed. The importer combines the physical attributes of portions that start together.

With formation data, the importer uses SUMO's [Rail model](../../Simulation/Railways.md#modeling_trains). It uses a recognized formation model before one named by a constituent or category. If there is no match, it uses Freight for freight services, ICE3 for a maximum speed of at least 200 km/h, or RB425. Complete, compatible propulsion ratings and explicit mean deceleration override the selected model's defaults. Timetables without usable formation data continue to use their category vehicle types.

# Input validation

The importers check the file type, version, and required sections before conversion. When `lxml` is installed, they also check the XML against the schema supplied by `--schema` or declared in the input file. Schema mismatches are reported as warnings. Use `--schema` with a local XSD to validate against a specific version or `--no-validate` to skip schema validation. Use `--verbose` to see why schema validation was skipped.

# Exported parameters

The importers preserve the following railML information as SUMO `<param>` elements. The infrastructure option `--all-params` also keeps the operational control point, track, and kilometrage metadata on train stops. The combined importer enables this option automatically.

| Output element | Parameter | Meaning |
| --- | --- | --- |
| Train stop | `ocpName` | OCP name when it differs from the stop's display name |
| Train stop | `ocp` | Source OCP identifier, with `--all-params` |
| Train stop | `trackCode` | Source track code when present, with `--all-params` |
| Train stop | `trackName` | Source track name when present, with `--all-params` |
| Train stop | `km` | Absolute position from the stop's cross section when available, with `--all-params` |
| Train stop | `kmDir` | Whether kilometrage increases (`up`) or decreases (`down`) in the stop edge's direction, with `--all-params` and known track kilometrage |
| Signal POI | `description`, `name` | Signal description and name label |
| Level-crossing or bridge POI | `name`, `pos`, `absPos` | Object name label, track-relative position, and absolute position |
| Bridge-related polygon | `name` | Name of the crossed element when present |
| Vehicle stop | `scheduled` | Scheduled departure or passing time stored for a waypoint whose passing time is advisory |
| Vehicle stop | `published.arrival`, `published.departure` | Public timetable times when present, relative to the first selected day |
| Vehicle stop | `operationalReserve` | Operational time reserve in seconds from the railML stop description |
| Vehicle stop | `additionalReserve` | Additional time reserve in seconds, also added to the stop duration |
| Vehicle stop | `commercial` | `false` for an explicitly non-commercial stop |
| Vehicle stop | `operationalStopOrdered` | `true` for a non-commercial stop that is explicitly ordered |
