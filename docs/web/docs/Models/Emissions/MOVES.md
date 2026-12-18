---
title: MOVES
---

# MOVES-based emissions

The MOVES model computes emissions and energy use per vehicle and simulation step from the operating-mode
rates of the US EPA's [MOVES](https://www.epa.gov/moves) emission model (MOVES6). It covers

- running exhaust: energy, CO<sub>2</sub>, CO, HC (total hydrocarbons), NO<sub>x</sub>, PM<sub>2.5</sub> and the fuel burned (or the electricity used by electric vehicles),
- start exhaust of vehicles that start their engine during the simulation,
- brake and tire wear PM,
- extended idle and hotelling (auxiliary power unit, shore power) of long-haul combination trucks.

The rates are those of one location (a US county), calendar year, month and day type with the weather of each hour
of the day, as MOVES computes them for a project-level run. Like MOVES, the model assigns one operating mode per
second from the vehicle's speed, acceleration and the road slope.

# The default data set

SUMO ships one small data directory, `data/emissions/MOVES`, which the model uses when **--moves-path** is not set.
It holds the MOVES6.0.0 national default rates for Washtenaw County, Michigan (FIPS 26161), calendar year 2025,
July, weekdays, with the default hourly weather of the MOVES database for that county and month, for eight classes
of model year 2020:

| Class | Vehicle |
|-------|---------|
| `MOVES/21_20_1_1_2020` | passenger car, gasoline |
| `MOVES/21_20_9_30_2020` | passenger car, battery electric |
| `MOVES/31_30_1_1_2020` | passenger truck, gasoline |
| `MOVES/32_41_2_1_2020` | light commercial truck, diesel |
| `MOVES/11_10_1_1_2020` | motorcycle, gasoline |
| `MOVES/42_48_2_1_2020` | transit bus, diesel |
| `MOVES/52_41_2_1_2020` | single unit short-haul truck, diesel |
| `MOVES/62_47_2_1_2020` | combination long-haul truck, diesel (with hotelling) |

These rates are an example of national defaults, not local data for any place: for a study, build a data directory
for its county, year, month and weather with the import tool and pass it with **--moves-path**. The directory's
`README.md` gives the command that rebuilds it and its provenance. A vehicle whose class is not in the data directory
is an error.

# Building a data directory

The import tool reads a dump of the MOVES default database (`.sql` or the `.zip` the EPA distributes in its
MOVES repository) and writes the rates of the requested vehicle classes into a directory of CSV files:

```
python tools/emissions/moves/importer.py --dump movesdb20260729.zip --county 26161 --year 2024 --month 5 \
    --day-type weekday --conditions weather.csv --classes classes.txt --out moves_data
```

Instead of **--dump**, the tool can download the database of a MOVES release itself with
**--download-tag** (e.g. `MOVES6.0.0`) and **--download-dir**. The download comes from the
[EPA MOVES repository](https://github.com/USEPA/EPA_MOVES_Model): read the EPA's terms for it (the repository's
`License.txt` and the [EPA's MOVES page](https://www.epa.gov/moves)) and confirm with **--accept-epa-license**.

| Option | Description |
|--------|-------------|
| **--dump** {{DT_FILE}} | the MOVES default database dump (.sql or .zip) |
| **--download-tag** {{DT_STR}} | download the database of this MOVES release instead of **--dump** |
| **--download-dir** {{DT_FILE}} | where **--download-tag** writes the zip |
| **--accept-epa-license** | confirms that you have read the EPA's terms for the download (the repository's `License.txt`) |
| **--county** {{DT_INT}} | the county (FIPS code) whose fuel supply, inspection/maintenance program and defaults are used |
| **--year** {{DT_INT}} | the calendar year |
| **--month** {{DT_INT}} | the month (1-12) |
| **--day-type** {{DT_STR}} | weekday or weekend |
| **--conditions** {{DT_FILE}} | (or **--default-weather**) a CSV file with the columns `hour,tempF,rh[,pressure_inhg]` and one row for each hour 0-23: temperature (°F), relative humidity (%) and optionally the barometric pressure (inHg) |
| **--default-weather** | instead of **--conditions**: use the default meteorology of the database, the hourly temperature and relative humidity (`zonemonthhour`) of the county's zone for the given month. The barometric pressure is the county's default, as without the `pressure_inhg` column. The tool refuses a county and month without such rows; `metadata.csv` records the source |
| **--classes** {{DT_FILE}} | a file with one class name per line (`#` starts a comment) |
| **--fleet** {{DT_FILE}} | instead of **--classes**: a file with `class,weight` lines (only the class names are used) |
| **--out** {{DT_FILE}} | the data directory to write |

Hours with the same weather share one set of rates (a condition). The tool refuses merged hours whose air
conditioning activity differs in the database: give such hours slightly different weather. The directory's
`metadata.csv` records the MOVES version, the database and the scenario it was built from.

The tool `tools/emissions/moves/fleet.py` derives a MOVES vehicle mix for an urban arterial from the same database:
it writes the class list for the importer (**--classes-out**), a `vTypeDistribution` with one vType per class
(**--vtypes**), and can give every vehicle of a route file a MOVES type (**--assign-routes**). Call it with **--help**
for its options.

# Emission classes

A vehicle uses the model with an emission class of the form

```
emissionClass="MOVES/<sourceType>_<regClass>_<fuelType>_<engTech>_<modelYear>"
```

with the MOVES ids of the source type, regulatory class, fuel type, engine technology and model year, e.g.
`MOVES/21_20_1_1_2018` (a 2018 gasoline passenger car). The class must be in the data directory given with
**--moves-path**. Common ids are:

- source types: 11 motorcycle, 21 passenger car, 31 passenger truck, 32 light commercial truck, 41 other bus,
  42 transit bus, 43 school bus, 51 refuse truck, 52 single unit short-haul truck, 53 single unit long-haul truck,
  54 motor home, 61 combination short-haul truck, 62 combination long-haul truck
- fuel types: 1 gasoline, 2 diesel, 3 CNG, 5 E85 (flex fuel), 9 electricity
- engine technologies: 1 conventional internal combustion, 30 battery electric

Fuel cell vehicles (engine technology 40) are not supported. The mass and road-load coefficients that determine the
operating mode are those MOVES uses for the source type (stored in the data directory), not the attributes of the
vType.

```xml
<vType id="car" vClass="passenger" emissionClass="MOVES/21_20_1_1_2018"/>
```

```
sumo -n net.net.xml -r routes.rou.xml --moves-path moves_data --device.emissions.probability 1 --tripinfo-output tripinfo.xml
```

# Options

| Option | Description |
|--------|-------------|
| **--moves-path** {{DT_FILE}} | the data directory written by the import tool; if not set, the directory `$SUMO_HOME/data/emissions/MOVES` is used when it exists (as for [PHEMlight5](PHEMlight5.md) with `data/emissions/PHEMlight5`) |
| **--moves-time-offset** {{DT_FLOAT}} | seconds added to the simulation time to get the time of day; *default:* **0** |
| **--moves-pm** {{DT_STR}} | what PM<sub>x</sub> reports: `exhaust` (running and start exhaust), `brake`, `tire` or `total` (their sum); *default:* **exhaust** |
| **--moves-pm-size** {{DT_FLOAT}} | the particle size of PM<sub>x</sub> in µm: 2.5 or 10; *default:* **2.5** |
| **--moves-hotelling-threshold** {{DT_FLOAT}} | the planned duration (s) from which a stop of a long-haul combination truck is spent hotelling; *default:* **3600** |

The options are available in [sumo](../../sumo.md), the routers [duarouter](../../duarouter.md),
[jtrrouter](../../jtrrouter.md) and [marouter](../../marouter.md) (for emission-based routing weights), and the
tools [emissionsMap and emissionsDrivingCycle](../../Tools/Emissions.md).

# Behavior

## Time of day

The rates of each step are those of the hour of the day of the simulation time plus **--moves-time-offset**
(e.g. 21600 for a simulation whose time 0 is 6:00). The hour wraps around after 24 hours.

## Operating modes

The operating mode of each second follows MOVES's rules from the speed and acceleration of the vehicle, its
vehicle specific power (from speed, acceleration and road slope) and, for braking, the speeds of the previous
seconds. The model therefore keeps a history per vehicle. All steps within one second use the mode of that second,
so the totals do not depend on the step length as long as it divides one second. Step lengths above one second
are possible but approximate (a warning is given).

## Starts

A vehicle with the [generic parameter](../../Simulation/GenericParameters.md) `moves.start` set to `true` (on the
vehicle or its vType) books the emissions of one engine start when it departs. The optional parameter `moves.soak`
gives the time since its engine was last switched off (minutes); without it, the start uses MOVES's distribution of
soak times for the source type and hour of the day. A vehicle whose engine SUMO switched off during a stop (see
[Standing vehicles](../Emissions.md#standing_vehicles)) books a start with the measured soak time when it drives on.
The start is spread over the first whole second after it.

## Brake and tire wear

If the data directory contains wear rates (directories written by the current import tool do), the model computes
brake wear from the operating mode and tire wear from the speed band of each second. **--moves-pm** chooses which
processes PM<sub>x</sub> reports and **--moves-pm-size** whether it is PM<sub>2.5</sub> or PM<sub>10</sub>. Whatever
**--moves-pm** says, the emissions device sums the three components separately and writes them to the
[tripinfo output](../../Simulation/Output/TripInfo.md#emissions) as `PMx_exhaust_abs`, `PMx_brake_abs` and
`PMx_tire_abs`; [TraCI](../../TraCI/Vehicle_Value_Retrieval.md#supported_device_parameters) reads the current
totals as the vehicle parameters `device.emissions.PMx_exhaust`, `device.emissions.PMx_brake` and
`device.emissions.PMx_tire`. Road dust is not included.

## Hotelling

A long-haul combination truck (source type 62) whose fuel has a hotelling mix in MOVES (diesel, CNG and electric)
spends a stop hotelling if the stop's planned duration is at least **--moves-hotelling-threshold** and SUMO switches
its engine off for it (the stop is longer than the vType parameter `shutOffStopDuration`). While it hotels, its
emissions are MOVES's mix of extended idle, auxiliary power unit, shore power and engine off for its fuel and model
year, instead of the zero of an engine that is off. Shore power is reported as electricity. Other classes, and
trucks at shorter stops or stops without a planned duration, keep the engine-off zero.

## Electricity and fuel

The electricity of battery electric vehicles is the energy drawn from the grid (battery energy divided by the
charging efficiency), as MOVES reports it. Fuel is the mass of fuel burned (with **--emissions.volumetric-fuel**
its volume; CNG has no volume and reports 0 with a warning). A flex-fuel class burns the fuel mix of the county's
fuel supply, mostly gasoline.

## Consumers without a vehicle history

The [mesoscopic simulation](../../Simulation/Meso.md), routing weights and emissionsMap compute emissions without a
per-vehicle history: the operating mode is that of the current speed and acceleration over one second, the
condition is that of hour 0 (a warning is given if the hours of the data directory differ), and neither starts nor
hotelling are booked.

# Known limits

- A vehicle parked off the road (in a parkingArea or with `parking="true"`) is not evaluated while it is parked:
  a truck that hotels there gets the hotelling of the whole parked time as one mass when it returns to the road.
  A truck still parked when the simulation ends gets no hotelling for that parking.
- Tire wear uses the speed band of each second. MOVES, given the speed trace of a link, applies the band of the
  link's mean speed to every second, including time spent standing in a queue, so the two differ on stop-and-go
  links (they agree on links driven at constant speed).
- The per-vehicle history is not saved in [state files](../../Simulation/SaveAndLoad.md): a simulation loaded from a
  saved state starts every vehicle without history, and the hotelling of trucks parked at that time is lost.
- The operating mode switches at whole seconds: a mid-second change of the emission class via TraCI takes effect at
  the next whole second.
- Errors in the data directory, and a MOVES class that is missing from it or lacks some of its rates, are written
  to the error log with their reason; the vType that refers to such a class is then also reported as an unknown
  emission class.

# Validation

The author compared the model and the import tool with MOVES6.0.0 project-level runs (running exhaust, starts,
brake and tire wear, hotelling): they agreed within a relative tolerance of about 1e-4 (tire wear on links driven at
constant speed, see [Known limits](#known_limits)). That comparison needs MOVES and its database and cannot be
reproduced from SUMO's repository: the tests there use synthetic data (one test the default data set) and check the
mechanics of the model and the import tool (operating modes, starts, wear, hotelling, the data directory), not
agreement with MOVES. The rates of the [default data set](#the_default_data_set) were spot-checked against
MOVES6.0.0 project-level runs of its scenario (gasoline passenger car and long-haul truck: running, start and
hotelling rates): they agreed within a relative difference of 1e-5.
