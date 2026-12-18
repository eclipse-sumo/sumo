---
title: NeTEx
---

# Introduction

The Network and Timetable Exchange ([NeTEx](https://netex-cen.eu/), CEN/TS 16614) format is the European standard for exchanging public transport network topology, stop definitions, lines, and timetables in XML. The tool `netex2pt.py` parses NeTEx publications and maps public transport routes, stops, vehicle types, and schedules onto a SUMO road or rail network. It reuses the map-matching and output pipeline of [gtfs2pt.py](GTFS.md) and requires `pandas` and `rtree`. Install `pyproj` to convert projected coordinates other than Dutch RD New (`EPSG:28992`), and install `lxml` to enable local XML Schema validation.

# netex2pt.py

`netex2pt.py` converts one or more NeTEx XML files into a SUMO stop additional file (`netex_pt_stops.add.xml`), a route and vehicle file (`netex_pt_vehicles.add.xml`), and a vehicle type file (`vtypes.xml`). The `--netex` option accepts a single `.xml` file, a gzipped `.xml.gz` file, a `.zip` archive containing multiple XML files, a directory of XML files, or a comma-separated list of paths. When multiple files are provided, cross-file references between stops, lines, calendars, and journeys are resolved in a single model.

The minimal invocation is:

```
python tools/import/netex/netex2pt.py --network <net-file> --netex <netex-file> --date <YYYYMMDD>
```

The `--date` option accepts both `YYYYMMDD` and ISO `YYYY-MM-DD` dates. When `--date` is omitted, all `ServiceJourney` elements are imported without date filtering. As with `gtfs2pt.py`, pass `--stops <ptstop-file>` to guide stop matching with known OSM stops, `--modes` to select transport modes, `--sort` to sort vehicle departures, `--write-arrival` to write scheduled arrival times, `--write-terminals` to record terminal metadata as `<param>` elements, `--join-blocks` to concatenate trips sharing a `Block`, and `--merged-csv-output` to export the normalized timetable table.

## National dialects

National NeTEx profiles differ in coordinate systems, calendar structures, and stop references. Pass `--netex-dialect` to select a profile explicitly, or omit it to let `netex2pt.py` detect the dialect from document metadata, frame types, coordinate systems, and identifier prefixes.

| Dialect | Profile | Key conventions supported |
| --- | --- | --- |
| `CEN` | Generic CEN NeTEx / EPIP | WGS84 `Longitude`/`Latitude` or `gml:pos`, `DayType`, `OperatingPeriod`, `UicOperatingPeriod` with `ValidDayBits`, `DayTypeAssignment`, `PassengerStopAssignment`, `VehicleType`, and `Block`. |
| `NL` | Dutch BISON NeTEx-NL | `EPSG:28992` (RD New) `gml:pos` conversion (with a built-in polynomial fallback when `pyproj` is absent), `AvailabilityCondition` with `ValidDayBits`, `RouteView`, and `UserStopCode` private codes. |
| `NORD` | Nordic NeTEx Profile (Entur) | `DatedServiceJourney` bound to `OperatingDay`, `ServiceAlteration` cancellations, `StopPlace`/`Quay` hierarchies, and multi-file ZIP publications. |
| `FR` | French NeTEx Profile (Profil France) | `FR-NETEX` frame metadata (`TypeOfFrameRef`), `<serviceJourneys>` containers, direct stop references on `ScheduledStopPoint`, `EPSG:2154` (Lambert-93) coordinates via `pyproj`, and `DayTypeAssignment` exceptions with `isAvailable`. |

## Schema validation

When `lxml` is installed, pass `--schema <local-xsd>` to validate every NeTEx XML source against a local XML Schema file before conversion. Schema mismatches are reported as warnings on standard error while conversion continues. Local paths referenced in `xsi:schemaLocation` are also validated automatically unless `--no-validate` is set.

## Supported NeTEx elements

`netex2pt.py` reads physical stop geometry from `Quay`, `ScheduledStopPoint`, and `StopPlace` elements linked through `PassengerStopAssignment` or direct references. It reads lines, routes, `ServiceJourneyPattern` and `JourneyPattern` stop sequences, `DestinationDisplay` headsigns, `TimetabledPassingTime` arrival and departure times (including `ArrivalDayOffset`, `DepartureDayOffset`, and `WaitingTime`), `VehicleType` passenger capacities, `Block` vehicle circulations, and `TariffZoneRef` fare zones. Passing points marked with both `ForBoarding=false` and `ForAlighting=false` are excluded from passenger stops. Pass `--use-netex-stopids` to name generated SUMO stops using `netex_<stop-id>`.
