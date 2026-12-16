# MOVES default data set

This directory is a data directory of SUMO's [MOVES emission model](https://sumo.dlr.de/docs/Models/Emissions/MOVES.html),
written by `tools/emissions/moves/importer.py`. The model loads it when the option `--moves-path` is not set.

## What it is

The rates of the US EPA's [MOVES](https://www.epa.gov/moves) model, release MOVES6.0.0, computed from the MOVES
default database (national defaults) for

- Washtenaw County, Michigan (FIPS 26161),
- calendar year 2025, July, weekdays,
- the default hourly weather of the MOVES database for that county and month (table `zonemonthhour`, one condition
  per hour of the day), with the county's default barometric pressure,
- the county's default fuel supply; the database has no inspection/maintenance program for the county.

It is an example of national defaults and **not local data for Washtenaw County or any other place**. For a study,
build a data directory for its own county, year, month and weather with the import tool and pass it with
`--moves-path`.

## Classes

Eight classes of model year 2020, named `<sourceType>_<regClass>_<fuelType>_<engTech>_<modelYear>` (use them as
`emissionClass="MOVES/<name>"`). The regulatory class of each source type and fuel is the one with the largest
share of that source type, fuel and model year in the database's `sampleVehiclePopulation`.

| Class | MOVES source type | Fuel | Regulatory class |
|-------|-------------------|------|------------------|
| `21_20_1_1_2020` | 21 passenger car | gasoline | 20 LDV |
| `21_20_9_30_2020` | 21 passenger car | electricity (engTech 30, battery electric) | 20 LDV |
| `31_30_1_1_2020` | 31 passenger truck | gasoline | 30 LDT |
| `32_41_2_1_2020` | 32 light commercial truck | diesel | 41 LHD2b3 |
| `11_10_1_1_2020` | 11 motorcycle | gasoline | 10 MC |
| `42_48_2_1_2020` | 42 transit bus | diesel | 48 Urban Bus |
| `52_41_2_1_2020` | 52 single unit short-haul truck | diesel | 41 LHD2b3 |
| `62_47_2_1_2020` | 62 combination long-haul truck | diesel | 47 HHD8 (the only class here with hotelling) |

Engine technology 1 is a conventional internal combustion engine.

## Rebuilding it

From the SUMO directory, with the MOVES6.0.0 default database dump `movesdb20260729.sql` (from
`movesdb20260729.zip` of the [EPA MOVES repository](https://github.com/USEPA/EPA_MOVES_Model), release tag
MOVES6.0.0) and a file `classes.txt` with the eight class names above, one per line in the order of the table
(the order of the rows in the CSV files):

```
python tools/emissions/moves/importer.py --dump movesdb20260729.sql --county 26161 --year 2025 --month 7 \
    --day-type weekday --default-weather --classes classes.txt --out data/emissions/MOVES
```

`metadata.csv` records the MOVES release, the database name, the
SHA-256 of the dump file, the scenario and the time the directory was written. The CSV files are the importer's
output, unchanged.

## Provenance and license

- Source: MOVES6.0.0 default database `movesdb20260729` (dump file `movesdb20260729.sql`), US EPA,
  <https://www.epa.gov/moves>.
- License: the US EPA MOVES team's reply of 2026-12-09 to the PR author (summarized in
  <https://github.com/eclipse-sumo/sumo/issues/18685>):

  > The MOVES software code is licensed under GPL-2.0. The data in the MOVES default database is a work of the U.S.
  > Government in the public domain. No other licensing applies to the default database.

  No MOVES code is part of this directory.
- The numbers were derived by SUMO's import tool, not by running MOVES. Spot checks against MOVES6.0.0 project-scale
  runs of the same scenario (gasoline passenger car and long-haul truck: running, start and hotelling rates) agreed
  within a relative difference of 1e-5.
