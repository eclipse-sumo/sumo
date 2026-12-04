---
title: Tutorials
---

!!! note
    These tutorials assume minor computer skills. If you run into any questions please read the page [Basics/Basic Computer Skills](../Basics/Basic_Computer_Skills.md).

# Beginner Tutorials
* [Hello World](Hello_World.md) - Creating a simple network and demand scenario with [netedit](../Netedit/index.md) and visualizing it using [sumo-gui](../sumo-gui.md)
* [OSMWebWizard](OSMWebWizard.md) - Setting up a scenario with just a few clicks using osmWebWizard.py; getting a network from OpenStreetMap
* [Quick Start](quick_start.md) - A more complex tutorial with [netedit](../Netedit/index.md); first steps in SUMO
* [Driving in Circles](Driving_in_Circles.md) - Work with [netedit](../Netedit/index.md); define a flow; let vehicles drive in circles using rerouters
* [SUMOlympics](SUMOlympics.md) - Create special lanes and simple traffic lights in netedit, more about flows and vehicle types, working with vehicle
* [Autobahn](Autobahn.md) - Build a highway, create a mixed highway flow, visualize vehicle speed, save view settings
* [Manhattan](Manhattan.md) - Build a [Manhattan mobility model](https://en.wikipedia.org/wiki/Manhattan_mobility_model)
* [Public Transport](PublicTransport.md) - Build a public transport scenario from scratch
* [TaxiService](TaxiService.md) - Build a taxi service from scratch

# SUMO User Conference Tutorials

The SUMO User Conference is an annual event organized by the German Aerospace Center (DLR) in Berlin. Since 2015, each conference begins with a SUMO tutorial session. Below you can find the tutorial material (slide deck and input files). Since 2019, the tutorials have also been recorded on video.

## Files
* [SUMO 2015](https://eclipse.dev/sumo/documents/2015/sumo2015_tutorial.zip): Network editing with xml patch, persons
* [SUMO 2016](https://eclipse.dev/sumo/documents/2016/sumo2016_tutorial.zip): Network editing, meso, containers, [New Features 2016 (Slides)](https://eclipse.dev/sumo/documents/2016/SUMO2016_new_features.pdf)
* [SUMO 2017](https://eclipse.dev/sumo/documents/2017/sumo2017_tutorial.zip): Network editing, randomTrips, calibrators (xml only), public transport (obsolete)
* [SUMO 2018](https://eclipse.dev/sumo/documents/2018/sumo2018_tutorial.zip): Fixing intermodal junctions, calibrators in netedit, junction model parameters, editing shapes
* [SUMO 2019](https://eclipse.dev/sumo/documents/2019/sumo2019_tutorial.zip): Network editing, visualizing traffic data, public transport from OSM, parking, netgenerate
* [SUMO 2020](https://eclipse.dev/sumo/documents/2020/sumo2020_tutorial.zip): Turn lanes, routeSampler.py, defining counting data in netedit, taxi/DRT
* [SUMO 2021](https://eclipse.dev/sumo/documents/2021/sumo2021_tutorial.zip): Traffic light layout, indirect left turn, TAZ, OD-traffic, GTFS
* [SUMO 2022](https://eclipse.dev/sumo/documents/2022/sumo2022_tutorial.zip): Network editing, flows, opposite driving, pedestrian crossings, parking search
* [SUMO 2023](https://eclipse.dev/sumo/documents/2023/sumo2023_tutorial.zip): Graphical diff, personFlow, plotting tools, analyzing repeated runs
* [SUMO 2024](https://eclipse.dev/sumo/documents/2024/sumo2024_tutorial.zip): Debugging simulation warnings, pedestrian models, flying taxis
* [SUMO 2025](https://eclipse.dev/sumo/documents/2025/sumo2025_tutorial.zip): Railway simulation, GTFS, detector count import, electric vehicles, automated charging
* [SUMO 2026](https://eclipse.dev/sumo/documents/2026/sumo2026_tutorial.zip): Podcars, state saving/loading, routing preferences

## Videos

<a class="no-arrow-link" data-youtube href="https://www.youtube.com/watch?v=UeaeCdLt_1o">Watch the 2019 Tutorial</a>
(a transcription is available [here](2019.md#transcription))
<br>

<a class="no-arrow-link" data-youtube href="https://www.youtube.com/watch?v=aiOQbaB-pWo">Watch the 2020 Tutorial</a>
(a transcription is available [here](2020.md#transcription))
<br>

<a class="no-arrow-link" data-youtube href="https://www.youtube.com/watch?v=tlshWdzFWpY">Watch the 2021 Tutorial</a>
(a transcription is available [here](2021.md#transcription))
<br>

<a class="no-arrow-link" data-youtube href="https://www.youtube.com/watch?v=urKtJj87X5M">Watch the 2022 Tutorial</a>
(a transcription is available [here](2022.md#transcription))
<br>

<a class="no-arrow-link" data-youtube href="https://www.youtube.com/watch?v=3J5KqOPT2qI">Watch the 2023 Tutorial</a>
(a transcription is available [here](2023.md#transcription))
<br>

<a class="no-arrow-link" data-youtube href="https://www.youtube.com/watch?v=9WCGxJDdY9s">Watch the 2024 Tutorial</a>
(a transcription is available [here](2024.md#transcription))
<br>

<a class="no-arrow-link" data-youtube href="https://www.youtube.com/watch?v=ccc2mnGX_Mg">Watch the 2025 Tutorial</a>
(a transcription is available [here](2025.md#transcription))
<br>

<a class="no-arrow-link" data-youtube href="https://www.youtube.com/watch?v=zrMRpP47T_M">Watch the 2026 Tutorial</a>
(a transcription is available [here](2026.md#transcription))

# JuPedSim Tutorials
* [JuPedSim Introduction](Jupedsim/JuPedSim_Intro.md)
* [Crossing Simulation](Jupedsim/crossing-simulation.md)
* [Definition of 2D Walkable Areas](Jupedsim/walkable_areas.md)
* [Routing](Jupedsim/routing.md)

# Advanced Tutorials
* [Hello SUMO](Hello_SUMO.md) - The simplest net and a single car set up "by hand"
* [ScenarioGuide](ScenarioGuide.md) - High level outline of the steps needed to build a simulation scenario
* [Cutting a Scenario](Cutting_a_Scenario.md) - Extract a network, routes, and additional objects from a larger scenario
* [HighwayDetector](HighwayDetector.md) - How to create a highway scenario based on induction loop data
* [RailwayScenario](RailwayScenario.md) - How to create a large railway scenario from OSM and GTFS data
* [FundamentalDiagram](FundamentalDiagram.md) - How to compute a fundamental diagram with SUMO
* [PT from OpenStreetMap](PT_from_OpenStreetMap.md) - Creating a runnable public transit scenario entirely from [OpenStreetMap](https://www.openstreetmap.org/)
* [Importing GTFS](GTFS.md) - Importing public transport schedules from public sources using the General Transit Feed Specification
* [Port](port.md) - Creating a scenario that simulates the port logistics of an arbitrary port from [OpenStreetMap](https://www.openstreetmap.org/)
* [Containerized SUMO](Containerized_SUMO.md) - Using SUMO to run a simulation inside a docker container
* [Containerized SUMO with GUI](Containerized_SUMO_GUI.md) - Running the SUMO GUI from inside a container

# TraCI Tutorials
These tutorials use the [Python-TraCI Library](../TraCI/Interfacing_TraCI_from_Python.md) for interfacing a python script with a running [sumo](../sumo.md) simulation.

* [TraCI4Traffic Lights](TraCI4Traffic_Lights.md) - An example for how to connect an external application to SUMO via TraCI for traffic lights control
* [TraCIPedCrossing](TraCIPedCrossing.md) - An example for building a pedestrian-actuated traffic light via TraCI
* [Simulating dynamic vehicular detours based on edge travel time (*external*)](https://medium.com/@fazekade/simulating-dynamic-vehicular-detours-based-on-edge-travel-time-in-sumo-e57a50457dba)

# Other

## External courses and tutorials

- [Curso de Simulação em Mobilidade](https://www.udemy.com/course/ferramenta-de-microssimulacao-de-trafego-sumo/): A Udemy tutorial in Portuguese courtesy of Ednardo Ferreira.
- [Traffic Simulation for Planning Applications](https://roadwayvr.com/TrafficSimulationforPlanningApplications/) - Use traffic simulation as a planning decision tool to model, test, and justify better designs: A free 12-week course by Ahmad Mohammadi.

## ITSC 2015

* Download the Tutorial Files at [https://sumo.dlr.de/daily/ITSC2015_tutorial.zip](https://sumo.dlr.de/daily/ITSC2015_tutorial.zip)

## Im- and Export
* [Trace File Generation](Trace_File_Generation.md) - Shows how to obtain vehicular trace files, usable for simulating vehicular communication

## Calibration/Validation
* [Calibration/San Pablo Dam](Calibration/San_Pablo_Dam.md) - Calibration of car-following parameter using vehicle passing times on observation points as used during the NEARCTIS summer school
<!--* [[Calibration/Berlin]] - Validation of a small inner-urban scenario of Berlin-->

<!-- ==Traffic Light Signal Control with MultiAgent Network== -->
<!--* [[MultiAgentControl]] - MultiAgent Control of Traffic Light Signals with Python -->

## Misc

- [Railway Tutorial](https://sumo.dlr.de/daily/workshop_rail_db2019.7z)

# Further Sources for Examples

## Bundled examples

The Windows packages include runnable examples in `docs/examples` under the SUMO installation directory. Open a `.sumocfg` file in [SUMO-GUI](../sumo-gui.md) or pass it to [sumo](../sumo.md) with `-c`. With SUMO on your PATH, run this example from the installation directory:

```bash
sumo-gui -c docs/examples/sumo/simple_nets/cross/cross1ltl/test.sumocfg
```

| Example | Directory under `docs/examples` |
| --- | --- |
| A one-lane intersection with traffic lights | `sumo/simple_nets/cross/cross1ltl` |
| Three buses with scheduled stops | `sumo/busses` |
| Angled roadside parking | `sumo/angled_roadside_parking` |
| Exporting vehicle trajectories | `sumo/output/cross3ltl_fcd` |
| Generating routes from flows with duarouter | `duarouter/flows2routes` |

The build generates these examples from the [examples manifest](https://github.com/eclipse-sumo/sumo/blob/main/tests/examples.txt). If your installation omits the bundle, extract a test as described below.

## Using Examples from the Test Suite
SUMO comes with a large set of tests, just browse them at [{{SUMO}}/tests](https://github.com/eclipse-sumo/sumo/blob/main/tests). They are set up to be running by using a testing environment, but it is also possible to extract them and execute using [sumo](../sumo.md) and/or the other tools of the package. In order to do so you can either clone the [GitHub repository](https://github.com/eclipse-sumo/sumo/) or use the [online test extraction](https://sumo.dlr.de/extractTest.php). In the online tool you enter the path to the test you like (e.g. [{{SUMO}}/tests/sumo/extended/rerouter/use_routing_device](https://github.com/eclipse-sumo/sumo/blob/main/tests/sumo/extended/rerouter/use_routing_device)) into the form and get a zip containing all the files.

If you have cloned the repository, you do not need the online form. Just go into the test folder and execute the "extractTest.py" script. For example, you may get the same example of using rerouters as following:

```
cd <SUMO_HOME>/tests
../tools/extractTest.py -o /tmp/test sumo/extended/rerouter/use_routing_device
```

will extract you an example for [rerouting vehicles](../Simulation/Rerouter.md) into /tmp/test.

The following examples use the same extraction workflow. For a test case, use its path relative to the repository's `tests` directory. Open the extracted `test.sumocfg` with SUMO-GUI or run duarouter with `-c test.duarcfg` for the intermodal example.

| Feature | Example |
| --- | --- |
| Electric vehicles and charging stations | [`sumo/devices/battery/chargingStations`](https://github.com/eclipse-sumo/sumo/tree/main/tests/sumo/devices/battery/chargingStations) |
| Parking areas | [`sumo/extended/rerouter/parking/angled_roadside_parking`](https://github.com/eclipse-sumo/sumo/tree/main/tests/sumo/extended/rerouter/parking/angled_roadside_parking) |
| Opposite-direction driving | [`sumo/opposite_direction_driving/overtaking_noconflict`](https://github.com/eclipse-sumo/sumo/tree/main/tests/sumo/opposite_direction_driving/overtaking_noconflict) |
| Circular rerouting | [Driving in Circles tutorial](Driving_in_Circles.md) |
| Closing a lane with a rerouter | [`sumo/extended/rerouter/closingLaneReroute/closingLane_with_rerouting`](https://github.com/eclipse-sumo/sumo/tree/main/tests/sumo/extended/rerouter/closingLaneReroute/closingLane_with_rerouting) |
| Calibrators | [`sumo/extended/calibrator/simple`](https://github.com/eclipse-sumo/sumo/tree/main/tests/sumo/extended/calibrator/simple) |
| Actuated traffic lights | [`sumo/tls/actuated/basic`](https://github.com/eclipse-sumo/sumo/tree/main/tests/sumo/tls/actuated/basic) |
| Intermodal routing by train, bus, and walking | [`duarouter/person/personTrip/intermodal_train_bus_walk`](https://github.com/eclipse-sumo/sumo/tree/main/tests/duarouter/person/personTrip/intermodal_train_bus_walk) |

# Unfinished Tutorials
The following tutorials are not yet completed

* [Output Parsing](Output_Parsing.md) - A complex tutorial using rerouters to drive in circles and analyzing simulation output

# Outdated Tutorials
The following tutorials are kept for completeness but are superseded by other tutorials/documentation

* [Import from OpenStreetMap](Import_from_OpenStreetMap.md) - Shows how to prepare a map from [OpenStreetMap](https://www.openstreetmap.org/) for traffic simulation
* [Quick_Start_old_style](Quick_Start_old_style.md) - Build a scenario by editing the edge and node files in a text editor instead of [netedit](../Netedit/index.md)
* [CityMobil](CityMobil.md) - Simulation of a parking lot management using automated buses. This TraCI tutorial was written before the implementation of pedestrians and parkingAreas
