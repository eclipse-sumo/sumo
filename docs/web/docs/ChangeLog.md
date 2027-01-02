---
title: ChangeLog
---
## Git Main ([nightly development builds](https://sumo.dlr.de/docs/Downloads.php#nightly_snapshots))

### Bugfixes

- sumo
  - Reduced unrealistic default acceleration and deceleration values for subway, rail_urban, tram and cable_car #20125
  - Fixed routing crash #18698
  - Option **--weights.tls-penalty** now gives connection-specific penalties for networks with internal lanes #16889
  - Fixed bug where pedestrians walked outside walkingarea shape #15041
  - Fixed crash when multiple collisions happen on the same lane #8842
  - Actuated traffic lights no longer enforce the initial `minDur` when simulation begins after step 0 #19339
  - Actuated traffic lights no enforce initial `maxDur` when simulation begins after stop 0 #20662
  - Fixed invalid routes when the loaded network does not use permissions but rerouters (or TraCI) set permissions #5261

- netedit
  - Fixed crash when attempting to create an overheadWire #20180
  - Fixed rendering of poly lineWidth and shape names #20802

- duarouter
  - Loaded stops with attribute 'trainStop' are no longer written as 'busStop' (also applies to sumo) #20383

- meso
  - fixed positioning of vehicles in sumo-gui without option **--meso-interpolate-pos** #20196 (regression in 1.29.0)
  - The effect of option **--meso-tls-penalty** is now updated when switching tls programs #2245
  - The effect of option **--meso-tls-penalty** now updates correctly over time for edges without vehicles #20386
  - Fixed bug in computation of **--meso-tls-penalty** #20384
  - Option **--weights.tls-penalty** now takes effect (in the absence of meso penalties) #19941

- netconvert
  - OSM: Fixed import of rail_crossing from crossing:ligh tag #19411
  - Edge removal and edge splitting now longer result in invalid pedestrian crossings #20336
  - Fixed walking area shape at dead ends #15038
  - Fixed invalid connection shape when loading custom shape for a turn-around #20389
  - Attribute allow="all" is now used to avoid loss of permissions from applying edge type defaults #5861

- TraCI
  - Context subscription to vehicle id list or count now takes into account the context radius #3473
  - Fixed crash on `person.appendStage` and `person.eplaceStage` with an invalid stage type #20722
  - Fixed crash on `trafficlight.getNextSwitch` when called on a rail signal #20810
  - Fixed crash on `person.setType` with the person's current type #20812
  - Fixed freeze on `vehicletype.setSpeedFactor` or `setSpeedDeviation` when the resulting distribution is not viable #20814
  - Fixed bug where `vehicle.moveToXY` does not map to the opposite direction lane #2835

- tools
  - randomTrips.py: Option **--error-log** now preserves routing errors from the initial random sampling #20161
  - gtfs2pt.py: Fixed invalid filtering of GTFS stops by network boundary #20766

### Enhancements

- sumo
  - CarFollowModel "Rail" now supports driver imperfect (vType attribute "sigma") #19968  
  - Edges now support attribute 'grade' to override the slope computed from z-coordinates #20160
  - Edges now support attribute 'curvature' to override curvature computed from geometry (i.e. for abstract networks) #18139
  - Custom connection permissions now take effect in networks without internal lanes #14604
  - Custom connection speeds now take effect in networks without internal lanes #20806
  - Added option **--lower-departspeed** which ensures vehicles with a numerical departSpeed value can depart if static limits (i.e. road speed) require a lower value #17852
  - speedup #11433, #19388, #19398, #19597, #20341, #19818, #19586, #19538, #19594, #19565
 
- netedit
  - Added support for edge attributes 'grade' and 'curvature' #20495
 
- netconvert
  - OSM now parsing maxspeed:lanes #6879
  - OSM import now considers option **--construction-date** when deciding on feature import #8555
  - now supporting edge attributes 'curvature' and 'grade' #20160, #18139
  - VISUM import now supports public transport stops that are defined independent of roads #8412

- duarouter
  - Added option **--repair.backtrack-stepwise** for fine-grained backtracking when repairing route #17374

- meso
  - Now supports option **--weights.separate-turns** #19943
  - speedup #20879

- sumo-gui
  - Added vehicle context menu function 'show stops' to list all past and upcoming stops and their attributes in tabular form #20357
  - Added vehicle coloring schemes 'by time since departure' and 'by distance traveled' #3311
  - Lane-to-lane connection arrows are now drawn with an outline to ensure contrast on all backgrounds #20776
  - Lane-to-lane-connection arrows are now shifted when drawing bidi-edges in 'spread' mode #20774
  - Now support attribute 'name' for POIs and polys #12673
  - Added open-recent menu for view settings files in the view settings dialog #20770
  - POIs with an image file and undefined color now default to 'white' to avoid tainting the image #1974

- TraCI
  - [traci.rerouter.setParameter](TraCI/Change_Rerouter_State.md) can now be used to change the probabilities for `<routeProbReroute>` #13214

- tools
  - gtfs2pt.py: GTFS extension vehicle_categories.txt is now supported #17931
  - gtfs2pt.py: Speed up GTFS parsing #20594
  - gtfs2pt.py: Now supports loading multiple GTFS (zip) files at once #18676
  - osmCheck.py: New tool for for pre-import OSM tag consistency and continuity checks #20300
  - inferVehicleCategories.py: New tool that synthesizes GTFS vehicle_category data based on service names #20334
  - generateRailSignalConstraints.py: Now recognizes order change (plan vs actual) in bidi section #14559
  - all tools now resolve relative paths in a config file relative to the config #13479

- all applications
  - Added option **--create-folders**. If this is set, output paths with missing folders will create the folders automatically #11977

## Version 1.29.0 (03.12.2026)

### Bugfixes

- sumo
  - Fixed invalid routes after delayed departure from a TAZ when using the rerouting device #18408
  - Fixed deadlock on a short lane when using the sublane model #18379 (regression in 1.24.0)
  - Fixed lane-changing deadlock with carFollowModel IDM #17483
  - device.rerouting.threshold.factor and device.rerouting.threshold.constant now apply to insertion rerouting if a complete route was loaded #18354
  - No longer skipping rerouting for some vehicles depending on their insertion time #18435
  - Fixed crash when person departs on a forbidden edge #18511
  - If the arrivalPos is ignored during rerouting, a warning is given #18512
  - Vehicles that teleport across an edge no longer count as entered/left in edgeData output #18524
  - Variable Speed Signs now restore all lanes to their original speed on reset even when these are different among the set of affected lanes #18536
  - Fixed invalid CCH routing with **--cch-update-threshold.factor** > 1 #18436
  - Fixed bug where taxi simulation did not terminate if no suitable taxi line was available #10918
  - Now warning when arrivalPos is ignored #5928
  - Fixed crash due to invalid rerouter behavior for person plans with multiple stages #18595
  - Option **--ignore-route-errors** now lets the simulation continue if departure-triggered persons do not have a valid vehicle #18596
  - Fixed invalid error when a rerouter closes a foot path #18601
  - Fixed slow loading of actuated traffic lights with many phases #18606
  - Fixed bug where wiedemann model blocks during lanechange (affects lane changing for all models) #16507
  - Fixed non-deterministic ordering of link-output #18778
  - keepRight behavior is now working even when setting lcspeedgain <= 0 #17793
  - fixed inconsistencies when running with **--threads**  #18779, #17003, #19125, #19341, #19385, #19429 (still experimental)
  - Option **--ignore-route-errors* now ignores invalid pedestrian plans #18623
  - Fixed unsafe lateral sublane movement with lcSigma #15932
  - Fixed crash when using **--device.rerouting.output** with routing preferences or **--weights.random-factor** #19343
  - Fixed non-deterministic output of bluetooth device #19417
  - Fixed defaults for some jupedsim models #19578
  - Fixed invalid waitingTime when aborting a ride with **--time-to-teleport.ride** #10335
  - Define a flow with `begin="containerTriggered"` is now working #19361
  - Fixed railway issues:
    - Fixed invalid predecessor lane used when inserting long train on short edge #18345
    - Fixed failure to reverse train near route end #18385
    - Fixed invalid error "Warning: Invalid approach information to rail signal 'junction ..." #17810
    - Fixed unsafe entry into occupied single track section #18395, #18529
    - Fixed deadlock due to invalid conflict #18394
    - Fixed deadlock caused by insertion into a siding #18415
    - Fixed problems when loading deadlock-output in order to avoid it from re-occurring #18432, #17826, #18422, #17922
    - Fixed failure to reach stop before reversal #18466
    - Fixed failure to detect railSignal deadlock #18467
  - Fixed issues that caused divergence when loading state:
    - initialization of CCH-router when vTypeDistributions are loaded from state #18365
    - rerouting device: vehicles that have not departed repeat no longer perform extra rerouting after loading state #18366
    - Fixed initialization of static traffic lights #18410
    - Fixed corner case with empty-string departLane #18398
    - vehicle on turnaround now restores its further lanes when loading state #18404
    - Now restoring internal link approach state #18406
    - Fixed invalid CCH rerouting vehicle types with speedFactor > 1 #18400
  - NEMA fixes:
    - Fixed NEMA lagging left turns never being served in coordinated mode: a coordinated phase followed by another phase on its side of the barrier was treated as a barrier phase. Barrier phases are now taken from the ring order, in free mode too. [documentation](Simulation/NEMA.md#leading_and_lagging_left_turns) #18453
    - NEMA controller type TS2 now finds the cycle zero (start of the first coordinated phase) in coordinated plans with a lagging left turn #18453
    - Fixed misleading error when loading invalid NEMA input #18514

- netedit
  - Fixed visibility of short connections in networks without internal links #18532 (regression in 1.23.0)
  - When called from sumo-gui with <kbd>Ctrl</kbd> + <kbd>T</kbd>, traffic demand loading now honors checkbox #18347 (regression in 1.26.0)
  - Setting no-internal-links=false in the options menu (F10) to add internal lanes to a network takes effect again #18356 (regression in 1.27.0)
  - Fixed invalid prompt to save network after activating "show connections" in inspect mode #18350 (regression in 1.27.1)
  - Fixed invalid activation of "save individual files" dropdown-button in a brand new network #18484 (regression in 1.28.0)
  - When calling sumo-gui with <kbd>Ctrl</kbd> + <kbd>T</kbd>, traffic demand loading now honors the checkbox #18377
  - The "save network" button now activates after recomputing a network with volatile options (SHIFT+F5) #18173
  - Fixed superfluous empty meanData file in saved sumocfg #17975
  - Fixed invalid sumocfg when netedit is saving plain-xml #16217
  - Fixed invalid loading of demand elements on reload when started from within sumo-gui #16137
  - Reloading now creates a new network when started with option **--new** #14354
  - Fixed inconsistent icon transparency #15044
  - Fixed centering the view in a new network #13872
  - The list of dataSets now updates when loading a file while in EdgeData-mode #18488

- sumo-gui
  - Fixed invalid error on reloading polygon file if SUMO_HOME is not set #13584
  - Fixed missing underline in object ids for warnings during network loading #18351
  - Fixed inconsistent image transparency #10380
  - Fixed crash when attempting to open a new 3D view while simulation is running #6307
  - Fixed hotkey for exiting fullscreen mode after interacting with the 3D view #18471

- netconvert
  - Fixed insufficient geo-precision in parquet output #18390
  - Fixed invalid track direction when processing OSM data with option **--railway.topology.repair** #18349
  - Options **--railway.topology.repair.stop-turn** now takes effect during initial network import #18452
  - OSM: fixed missing public transport stops #18454
  - OSM: various minor fixes when parsing turn restriction, speed units, directional speeds, oneway streets and busway lane counts #19410, #19415
  - OSM: Disallow pedestrians on sidewalk:left=separate #19412
  - Fixed non-deterministic roundabout guessing #18375
  - Fixed missing traffic light signal at pedestrian crossing #18599
  - Fixed misidentification of roundabouts #18695
  - Option **--ignore-errors** now works when loading ptlines with a reduced network #8528

- meso
  - Fixed extreme slow-down when running simulation with option **--time-to-teleport.disconnected** #18357 (regression in 1.28.0)
  - Fixed invalid junction effects by overtaken vehicle #18402
  - Fixed inconsistent queue outputs **--meso-interpolate-pos** #18396
  - Fixed invalid early event time before a tls switches to green #18474
  - Fixed crash with option **--meso-lane-queue** involving internal lanes #18683
  - Fixed invalid effects of **--meso-edgelength** on behavior of **--meso-ltm** #18388
  - state-saving:
    - multiple issues where state was not properly restored #18362, #18363 (regression in 1.28.0)
    - now restoring tripinfo timeLoss #18398
    - meso-ltm specific state is now restored #18364
    - Now restoring detector state for actuated traffic lights #18409

- duarouter
  - Fixed invalid abort of train routing when running with **--ignore-errors** (also affects sumo) #18335
  - Fixed crash during railway routing (also affects sumo) #18340, #18442
  - Fixed invalid route output with **--bulk-routing** #18355
  - Fixed error 'route is not valid' with option **--bulk-routing** #17752
  - stop arrival times in named route are now shifted by vehicle departure #18483
  - Fixed crash when loading calibrator with a flow #18597
  - Now validating walks with edges #18598

- traci / libsumo
  - functions `trafficlight.setNemaMaxGreens` and `trafficlight.setNemaSplits` now work again in free mode #18513 (regression in 1.13.0)
  - some retrieved laneChangeModel parameters (for querying internal model state) with floating point values are no longer rounded to ints #18463 (regression in 1.27.0)
  - Fixed crash in `simulation.loadState` with meso #18389 (regression in 1.28.0)
  - Fixed crash on `vehicle.remove` and `vehicle.replaceStop` when using meso (partially a regression in 1.28.0) #19194
  - Fixed simulation failure when replacing a person stage with a negative index. #18508
  - Fixed a crash in `vehicle.moveToXY` when keeping a route whose lanes prohibit the vehicle class. #18497
  - Fixed invalid event time after adding a stop with default duration in meso #18392
  - Fixed libsumo crash when using `vehicle.moveToXY` and repeatedly restarting the simulation #18457
  - the python parts of libsumo and libtraci live now in pysrc intead of tools avoiding conflicts in the search path #18523
  - several consistency fixes when working with subsriptions #18498, #18499, #18496, #18506
  - Fixed handling of invalid moveToXY angles #18500
  - Fixed inefficiency when sending commands #18503
  - Fixed transport failures and connection recovery #18495
  - Fixed inconsistent positioning when aborting walks on a walkingarea #19335
  - Calling `person.remove` now correctly registers with outputs #9245

- tools
  - gtfs2pt.py: fixed crash #18446 (regression in 1.27.1)
  - gtfs2pt.py: option **--write-arrival** now takes into account minimum stop duration in a sub-net #18491
  - gtfs2pt.py: option **--min-stops** is now working in all use cases #18494
  - gtfs2pt.py: Change default of option **--distance-penalty** from 2 to 1.2 to avoid unrealistic detours #18341
  - plotStops.py: fixed invalid timing for named routes #18450
  - scheduleStats.py: fixed invalid statistics key if tripId is not used #18485
  - scheduleStats.py: fixed crash when there are no matches #18486
  - routeSampler.py: option **--init-input** now works when loading multiple data intervals #17687
  - generateRailSignalConstraints.py: Fixed duplicate conflicts #12083
  - sumolib: keep spatial caches for lanes coherent across queries #18502
  - tlsCycleAdaptation.py: fixed sub-hour flow-scaling #14187

### Enhancements

- sumo
  - When setting option **--vehroute-output.cost**, the initial route cost is now included #18378
  - The JuPedSim coupling has been redone, giving direct access to the JuPedSim Python module #18128
    - Make sure you have an active python environment with the jupedsim module installed, when running the model.
  - Added simulation option category 'persons' #6374
  - NEMA controller: new parameter *reservicePhases* serves a coordinated phase again in the same cycle when its lagging left turn gaps out. [documentation](Simulation/NEMA.md#leading_and_lagging_left_turns) #18453
  - vType attribute 'acceleration' can now be used to scale the acceleration computed from traction and resistance for carFollowModel 'Rail' #13054
  - Option **--device.fcd-replay.file** is now officially supported for replaying recored trajectories (though experimental support started in 1.20.0) #1922
  - Charging stations support vehicle-to-grid: with the new attribute `dischargePower`, stopped vehicles with battery parameter `device.battery.maximumDischargeRate` > 0 are discharged down to `device.battery.minimumChargeLevel`. The discharged energy is reported in battery-output, chargingstations-output and tripinfo-output. [documentation](Models/Electric.md#vehicle-to-grid) #18656
  - Charging stations support trapezoidal session power ramps and pre-departure decoupling via optional attributes `chargeRampUp`, `chargeRampDown` and `chargeStopDelay`. [documentation](Models/Electric.md#session_power_ramps_and_stop_delay)
  - Battery devices support the vehicle BMS limits `device.battery.minimumSoC` (kept when discharging into a charging station) and `device.battery.maximumSoC` (charging ceiling) as well as a [state of health](Models/Electric.md#battery_state_of_health) (`stateOfHealth`, `capacityLossPerCycle`) which reduces the usable capacity.
  - speedup
    - Improved speed of computing safety interlocks when loading new train routes #18387-
    - Taxi dispatch algorithm "greedyClosest" now runs much faster #7668
    - Improvement in running time in the junction model (~8% simulation speed) #18776
    - Improvement in parallel running time #18777 (still experimental)
    - Various improvements in data structures and branch pruning #19386, #19392, #19400, #19394, #19389, #19390, #19391

- sumo-gui
  - Converted some buttons into checkboxes in the locate dialog #9925
  - Status line icons now indicate whether micro or meso is running and which pedestrian model is active #9228
  - Added exit help text to Full Screen Mode #7610
  - Keyboard <kbd>Ctrl+Shift+W</kbd> now toggles status line and message window (also in netedit) #15141
  - Add guiShape values "drone", "cable_car" and "wheelchair" #14647
  - There is now a news feed available in the help menu and every 30 days it also notifies the user in the status bar if news are available #19346

- meso
  - vType-specific timeToTeleport now takes effect #18359
  - Added option **--meso-lookahead** and meso edge type attribute `lookahead` to permit route-specific queue choice when simulating with option **--meso-lane-queue**. This avoids unrealistic jam-propagation if some turns are blocked #18299
  - Overtaking by one vehicle now longer influences overtaking probability for another vehicle through shared RNG (with option **--meso-overtaking**) #18477
  - small speedup: #19556

- netconvert
  - Added options for setting default actuated tls params #10836
  - OSM: default typemap now imports railway=narrow_gauge #18447
  - OSM: now importing ETCS2 block signals. When setting option **--osm.etcs-moving-block** the corresponding tracks default to moving-block behavior. #18492
  - OSM: now warning about inconsistent lane number information, using the lower value #10315
  - Option **--railway.signal.guess.by-stops** no longer creates useless signals at terminal stops #18531
  - Added option **--keep-edges.components.keep-ptstops**. Settings this to `false` allows dropping rail components despite having public transport stops #18535
  - Connections and crossings now support user-defined params #4360

- duarouter
  - Now issues a warning if options **--begin** and **--end** exclude all loaded traffic (also applies to marouter) #12743
  - CHRouter now report unsupported features #17721

- TraCI
  - Added function `edge.getMaxSpeed` #14489
  - Calling function `edge.adaptTraveltime(edgeID, INVALID_DOUBLE_VALUE)` now resets stored edge traveltimes #5827
  - When changing lane permissions, the internal lanes connected to that lane will automatically be updated (also affects rerouters) #18264
  - Function `vehicle.getParameter(vehID, 'device.tripinfo.PARAM')` now additionally supports PARAMs `depart,departPos,departSpeed,departDelay,duration,rerouteNo` #11310
  - Added offset member to `TraCILogic` and `traci.trafficlight.Logic` #14735
  - command logging (`traceFile`) is now working with multiple connections #18504
  - Can now modify W99 model params #15421
  - `traci.parkingarea.getParameter` now supports "capacity", "occupancy", "reservationCount" and "reservationIDs" #18632
  - `traci.rerouter.setParameter` and `getParamter` now support "probability" #12110
  - Added functions `chargingstation.getDischargePower` and `chargingstation.setDischargePower` and battery device parameters `maximumDischargeRate`, `minimumChargeLevel`, `energyDischarged` and `totalEnergyDischarged` for [vehicle-to-grid](Models/Electric.md#vehicle-to-grid) #18656
  - `chargingstation.getParameter` and `chargingstation.setParameter` now support `chargeRampUp`, `chargeRampDown`, `chargeStopDelay` and read-only `actualPower` for [session power ramps](Models/Electric.md#session_power_ramps_and_stop_delay)
  - Battery device parameters `minimumSoC`, `maximumSoC`, `stateOfHealth` and `capacityLossPerCycle` can be retrieved and set, and `effectiveCapacity`, `totalEnergyCharged` and `equivalentFullCycles` can be retrieved with `vehicle.getParameter` ([documentation](Models/Electric.md#battery_state_of_health))

- tools
  - osmWebWizard.py: added option **--language** to localize the web UI #13081
  - osmWebWizard.py: now supports all UI options on the command line #12308
  - gtfs2pt.py: now runs much faster due to better caching #18333, #18339
  - gtfs2pt.py: always use stop before reversal to avoid skipping #18393
  - gtfs2pt.py: The new option **--coupling remove** can be used to avoid duplicate vehicles for trips that travel as a coupled train #18451
  - gtfs2pt.py: Option **--parking-threshold** now also applies to stop beyond the given duration as computed from known arrival/departure times as well as from estimated arrival times #18460, #18490
  - patchRailPriorities.py: Added option **--add-signals** which adds signals to all identified sidings that lack them #18458
  - patchRailPriorities.py: Added option **--routing-threads** to speed up siding search (new option also available for createOvertakingReroutes.py) #18455
  - sumolib: added helper function `net.getNearestLane` #9004
  - sumolib.xml.parse_fast with `optional=True` no longer requires listing all optional attributes #17402
  - tripInfoByTAZ.py: option **--output** now writes `<tazRelation>` elements which can be loaded by other tools instead of `<odInfo>` #18479
  - route_departOffset.py: now handles human readable times #18481
  - route_departOffset.py: Added option **--cumulative** to allow shifting by a cumulative offset (i.e. to enforce a minimum spacing between departures) #18487
  - route_departOffset.py: Now permits negative and random offset #10374
  - netdiff.py: added option **--ignore-attributes** to limit difference detection #11824
  - xml2csv.py: added option **--decimal-separator** to simplify output that the German version of Excel can read #1497
  - randomTrips.py: avoid superfluous calls to duarouter to speed up processing #18113
  - randomTrips.py: Added option **--fringe-probability** to generate a defined proportion of trips on the network boundary (**--fringe-factor** is relative to the total number of fringe edges so it may require multiple attempts to set a proportion#19685
  - randomTrips.py: Added option **--edge-type-probability-file** to generate a defined proportion of trips on specific edge types (or routingTypes). This is the same simplification as for **--fringe-probability** #15882
  - duaIterate.py: Added option **--max-teleport-ratio** which adapts traffic scaling to congestion and avoids gridlook #1408
  - cutRoutes.py: now compatible with persons #12246
  - osmMapReview.py: new tool to help prepare OpenStreetMap review reports from SUMO diagnostics #19153


### Miscellaneous

- Fixed file output compilation when zlib support is disabled
- Fixed VISSIM import documentation language #6082
- Fixed gprof/profiling build so that it generates profiling output again with newer compilers #18386
- SUMOLibraries should now be downloaded as a released zip instead of doing git clone #18331
- Fixed divergent behavior on macOS arm64 vs Linux x86_64 due to inconsistent compiler defaults #18344
- Added [documentation for TraCI API versions](TraCI/API_Versions.md) #17430
- gtfs2pt.py: using an optional internal java map-matching library are no longer supported #17937
- Removed undocumented cmake option COMPILER_DEFINITIONS due to a name clash, use CMAKE_CXX_FLAGS_INIT instead
- Python wheels for libsumo and eclipse-sumo are now consistently built without support for OSG and ffmpeg and have their libraries in the external sumo-data wheel. #17459
- SUMO compilation now requires CMake 3.8 and a C++17 enabled compiler #18430
  - Dropped support for ubuntu 16.04 and Debian 9
- Wheels for Python 3.15 have been added
- CI builds on GitHub only run a reduced set of platforms and python versions for PRs now #18694
- local docs avoid internet access until user request #17247
- We do not provide [manylinux2014](https://github.com/pypa/manylinux#manylinux2014-centos-7-based-glibc-217) wheels anymore #18438
- Added [tutorial](Tutorials/Cutting_a_Scenario.md) for cutting a smaller scenario from a bigger one #19722


## Version 1.28.0 (08.10.2026)

[Downloads](https://sumo.dlr.de/docs/Downloads.php)

### Bugfixes

- sumo
  - Defining a closingReroute with attribute 'until' now interprets the time correctly again #18322 (regression in 1.26.0)
  - Using rerouters to *increase* permissions from those in the *.net.xml* is working again (internal lanes must always be modified explicitly). #18263 (regression in 1.27.1)
  - Fixed invalid error when using idle-algorithm 'taxistand' with an initial stop #18162
  - Warnings generated by trainStops are now reported as such #18200
  - Warnings from entryExitDetector (E3) regarding persons are now worded correctly #18242
  - Fixed crash/misdetection when trying to detect persons on E3 detector #18230
  - Fixed crash related to chargingStations with totalPower restrictions #18241
  - Fixed invalid departPos-warning when inserting on curved multi-lane turning lane #18246
  - Fixed emergency braking / deadlock when vehicle departs on a junction an is directly followed on a parallel lane #18236
  - Setting parameter `lcCooperativeHelpTime` is now working #18249
  - Rerouter-closingReroute without allow/disallow no longer resets edge permissions to 'all' #18262
  - Saved vehicle state now restores junction timing variables #18248
  - Fixed bug where option **--replay-rerouting** fails if a vehicle reroutes before departure and again in the depart step #18278
  - Fixed bug where parking vehicles could not enter the road at a busStop #17638
  - Fixed inefficient cooperative speeds during lane changing for carFollowModel *IDM* #17502
  - Fixed invalid error in sublane simulation with bidirectional lanes #18280
  - Fixed deadlocks and unsafe driving in sublane simulation #18281
  - Fixed bug where vehicles were kept in the simulation despite insertion failure for longer than option **--max-depart-delay** #18284
  - Fixed negative timeloss when using the AGLOSA device #18239
  - Changing permissions (with rerouters or TraCI) now work if the loaded network had default permissions ("all") #18317
  - Closing a turning lane with a rerouter now affects routing even if the vehicle was configured to ignore temporary closures (device.rerouting.mode 8) #18302
  - Time spent with scheduled stops no longer lowers average trip speed returned in statistic-output #18305
  - Fixed crash when pedestrians pass a rerouter while also having an upcoming ride in their plan #18329

- sumo-gui
  - Configuring language settings is working again #18229 (regression in 1.27.1)
  - Fixed crash when coloring by insertion backlog #18215
  - Fixed crash when trying to render a long partial vehicle that has already left the simulation (sublane) #18271
  - No longer creating an invalid file when attempting to save a snapshot in an invalid format #14763
  - Fixed crash when using "Reload" or "Quick-Reload" after network loading failed #18320
  - Translations did not work in the windows release #18229 (regression in 1.27.0)

- meso
  - Fixed exaggerated headways when passing short edges #18315 (regression in 1.10.0)
  - Fixed invalid jam dynamics when running with internal links #18131
  - Fixed invalid jam dynamics at short edges #17416
  - Fixed invalid error 'too close too brake' when inserting stop #18163
  - Fixed crash when using idle-algorithm 'taxistand' #18159
  - Fixed right-of-way violation that was causing gridlock in roundabout and exaggerated junction throughput #18258
  - Time-to-teleport now works if a vehicle is blocked from leaving stop edge #18318
  - Fixed invalid waitingTime when stop ends while blocked from entering the next segment #18323

- netedit
  - Fixed invalid error when loading additional object defined at lane end #18286 (regression in 1.20.0)
  - Fixed invalid connection shapes after computing the network for the first time #16885 (regression in 1.22.0)
  - The menu function for saving .sumocfg with save-as is working again #18150 (regression in 1.26.0)
  - The button for saving the .sumocfg is now functional again after loading a network #18151 (regression in 1.26.0)
  - Junction context menu operation 'clearing connections' no longer generates an invalid network if the junction had tls-controlled pedestrian crossings #18145 (regression in 1.27.0)
  - setting "random" as color value for vehicles is now working #18014
  - Fixed display problems when selecting demand elements #17012
  - Vehicle parameters are no longer lost when transforming trip to flow #17333
  - The net "knows" that it needs to be recomputed after changing netedit processing option #15947
  - vehicle stack indicator is now working when defining multiple vehicles-over-route on the same route. #14956
  - stacked vehicle indicator now updates after editing departLane #16517
  - Adding a stop to a route no longer adds it to a flow over that route instead #17020
  - Fixed default file extension in file dialog for demand elements #18073
  - Deletion-protections now cover calibrator Flows #17439
  - Fixed crash after loading an invalid network #18244

- netconvert
  - Fixed invalid link index for second part of multi-lane internal edge #18282 (regression in 1.22.0)
  - Fixed missing connections in networks with dedicated bus lanes #18181 (regression in 1.23.0)
  - Fixed crash when rail signal connection link index is patched #18142
  - OSM: no longer importing superfluous tls where tram runs on road #18146
  - Fixed missed joins when using **--edges.join-tram-dist** on a network with joined junctions #18154
  - When option **--sidewalks.guess** is set, high-speed edges without sidewalks are no longer modeled as shared space #18170
  - Setting options **--plain-output-prefix** and **--output.format csv** now writes files with *.csv* extension #18171
  - Fixed crash when using **--plain-output-prefix** and **--output.format parquet** #18179
  - Fixed several issues that caused invalid content to be written when using options **--plain-output-prefix** and **--output.format csv** #18180, #18175, #18197, #18189

- tools
  - drtOnline.py: fixed failure to dispatch vehicles that have an underscore ('_') in their id. #18167
  - gtfs2pt.py: fixed duplicate vehicle ids when using option **--join-blocks** to join trips with different route_ids #18209
  - gtfs2pt.py: fixed duplicate busStop in output with option **--use-gtfs-stopids** #18237
  - gtfs2pt.py: fixed invalid route output when repairing distinct routes that have the same trace #18240
  - gtfs2pt.py: routes with the same sequence of stops but different timing are now distinguished #18238
  - gtfs2pt.py: fixed invalid cache-reuse when called twice with different input networks #18291
  - csv2xml.py: fixed problem when converting plain.nod.csv #18176
  - route2poly.py: now handles rou.alt.xml files #18327
  - plotting tools: fixed error when Matplotlib version string contains non-integer components #18294

### Enhancements

- sumo
  - Added carFollowModel NaSch (Nagel Schreckenberg) #12182 (Thanks to Jerry Lin)
  - Added option **--slope-centered** to replicate simplified slope computation found in other simulators #18111
  - In carFollowModel 'Rail', curvature is now computed by integrating over a configurable distance (default 100m) to smooth piecewise linear geometry. #18138
  - vehicle types can be initialized with values from another vType by using attribute `refId` #18144
  - Elements `<edgeData>` and `<laneData>` now support attribute `speedThresholdRelative` as an optional condition for recording `waitingTime` #18161
  - vTypeDistribution can now reference an existing vType using attribute `refId` without creating a new type (similar to routeDistributions). This fixes a problem with vTypeDistributions created by netedit being unusable since version 1.25.0 #18178
  - Added option **--queue-output.aggregation** {{DT_TIME}} for writing per-edge queue length statistics (max, median, configurable percentile in vehicles and meters) aggregated over the given period (e.g. a traffic light cycle). The reported percentile defaults to 95 and is configurable with **--queue-output.percentile**
  - Added option **--queue-output.speed-threshold** to configure the maximum speed for counting a vehicle as queued (default 1.39 m/s)
  - queue-output now supports column based output formats (CSV, Parquet) and the option **--queue-output.skip-empty** to omit time steps / intervals without a queue
  - initial person routing can now use multiple threads #18268
  - meandata output has an attribute `distance` #18255
  - meandata values for net, emissions and noise can now be merged into a single line or table row #18254
  - Added laneChangeModel parameters `lcCooperativeMinSpeed` and `lcCooperativeHelpThreshold` which make cooperative yielding dependent on ego speed and also on the speed difference between ego and the blocked vehicle which requires help #17717
  - Rerouters now support `viaProbReroute` for rerouting vehicles but keeping it's destination. This can be combined with closingReroute for fine-grained control over detours #18316
  - Stop attribute 'duration' now accepts a [distribution string](Simulation/Randomness.md#specifying_distributed_input_values) #17647

- netedit
  - Added visualization toggle switch for showing start and end symbols (S, E) for polygons #17911
  - edgeData / laneData attribute `aggregate` now permits the special value `taz` #17342
  - data mode: Dragging the mouse will <kbd>Ctrl</kbd> is held, now moves the view #17139
  - Polygons now support attribute "height" #18140
  - allow setting options that are only applied during "compute with volatile" #18174
  - vTypeDistributions now show up in type-combobox in vehicle mode #18149
  - gui option "disable hide by zoom" is now stored in registry #16972
  - netedit config values concerning loaded files are no longer editable. They are instead manipulated by loading files or editing the 'file' attribute of loaded elements
  - added 'show edge parameter' to the lane context menu
  - added 'delete' item in every context menu #15050
  - Connection mode now allows to hide connections not originating from the current source edge to reduce clutter #16677
  - Connection mode now also allows to toggle the 'show connections in inspect mode' toggle (for better discoverability of this feature) #16677
  - Connection mode now allows to inspect any connection via clicking #16677
  - Added Checkbox to enable/disable filled drawing of walking areas #17981
  - In additional mode, during access creation, a dotted contour is drawn around viable access lanes #17091
  - Added attribute "routeProbe" to calibrator-flows #17417

- sumo-gui
  - Added new bottom bar icons/labels that track important scenario-health metrics: The total number of vehicles that are insertion-delayed and the percentage of teleports relative to the total number of inserted vehicles #18066
  - in meso, the edge context menu now permits to inspect lane attributes (i.e. to check lane permissions) #18265
  - Added a context menu to the Message Window (also affects netedit) #10453
  - When coloring roads with a brighter color, turning arrow colors are adjusted automatically for contrast #12062
  - The coordinate display in the bottom bar now supports pasting lat,lon coordinates. The view dialog also supports lon and lat entry #11534
  - Improved consistency of *show tooltip* buttons when multiple views are open #12420


- duarouter
  - vTypeDistribution can now reference an existing vType using attribute `refId` without creating a new type (similar to routeDistributions) #18178
  - It is now possible to repair routes with stops after removing parts of a network (including busStops) with options **--repair --ignore-errors** #18133


- netconvert
  - Added option **--dlr-navteq.plain** for adding extra attributes in plain output #18287

- polyconvert
  - Now importing polygon height from OSM #18216

- meso
  - Added option **--meso-ltm** which activates an [improved jam-dynamics model](Simulation/Meso.md#ltm_alternative_longitudinal_model) #18203
  - Refactored data structure to reduce running time by 5-9% #18207
  - Now supports traffic light type 'actuated' #8735
  - Added inductionLoop attribute `mesoTLS`. Detectors with this attribute can be used as custom detectors for actuated traffic lights (i.e. to register vehicles of a specific type) #18245
  - Option **--queue-output** is now supported. Queue lengths are measured per segment queue based on vehicle entry order and, when **--meso-interpolate-pos** is set, on interpolated positions #18212  -
  - Added warning when loading a network with multi-modal edges where a risk of miscalculating capacity exists #4113

- traci
  - Added function `vehicle.getShadowLaneID` #7407
  - Added functions for getting aggregated traffic data from traci.meandata #9242

- tools
  - instantOutToEdgeData.py: added option **--poi-output** to visualize extra values and aid in debugging #18166
  - edgeDataFromFlow.py: added option **--turn-output** to write edgeRelations for detectors that have a unique successor edge #17955
  - edgeDataFromFlow.py: added option **--skip-incomplete** to exclude data from incomplete cross-sections #18182
  - flow2POI.poi: added [new tool](Tools/Detector.md#flow2poipy) for visualizing detector flow #18193
  - randomTrips.py: Now warns when routing personTrips with mode public and without pt input #18006
  - randomTrips.py: Added option **--return-to-origin** which can be used with **--intermediate** to model return trips. #14817
  - gtfs2pt.py now interprets extended gtfs trip modes. The default interpretation of mode 109 was changed to 'train' as this is by far the more common case. Special cases such as Berlin and Hamburg where 109 is mapped as 'light_rail' in OSM can be handled by setting the new option **--sbahn-is-light-rail** #18292
  - gtfs2pt.py: Added option **--write-arrival** to include scheduled arrival times in the output #18306
  - gtfs2pt.py: Now supporting extended route_types #17817
  - diffMerge.py: [new tool](Tools/Net.md#diffmergepy) for helping to merge conflicts when trying to integrate two sets of network changes #18096
  - flowConservation.py: [new tool](Tools/Detector.md#flowconservationpy) to sanity check edgeData around junctions #18183
  - filterDistricts.py: added option **--min-connections** to filter out sources with to few outgoing edges and sinks with to few incoming edges #10618

### Miscellaneous

- traci.lane.getAllowed() now returns the complete list of allowed vehicle classes if all classes are allowed. This avoids ambiguity between having "all" or "nothing" allowed #18201
- JuPedSim now uses it's own RNG #18153
- UI element "Create short edge" now only shows up in JuPedSim mode #16369
- Building SUMO requires now a C++14 compiler (e.g. gcc5 or later)
  - SUMO will not build on a plain CentOS7 anymore (but you can still build it there if you update the compiler)
- Windows builds (nightly and release) now use Visual Studio 2026
- Removed stationFinder device parameter `maxChargePower`. It was never in use because the quantity in question is already defined by `device.battery.maximumChargeRate` #18275
- As a consequence of fixing #18131, meso defaults to running with internal links if they are present in the network (which improves accuracy in route length and positioning but slightly reduces simulation speed).
- The docker images ghcr.io/eclipse-sumo/sumo:v1_23_0 to v1_26_0 were broken and were republished #18274


## Version 1.27.1 (25.06.2026)

[Downloads](https://sumo.dlr.de/releases/1.27.1/)

### Bugfixes

- sumo
  - Fixed crash in sublane simulation with unusual turning lanes #18030 (regression in 1.27.0)
  - Fixed invalid strategic lane choice when connections have reduced permissions #18034
  - Fixed extreme reduction in simulation speed when setting high road speed limits in a dense road network #18038
  - Fixed insufficient backward safety gaps with respect to minGap #18042
  - Fixed insufficient backward safety gaps on lanes that are shared by road and rail traffic #18041
  - Loading state with an invalid begin time no longer results in an unexpected simulation start time #18048
  - Fixed bug where sampling from vTypeDistribution diverged after calling **--load-state** #16989
  - Fixed diminished energy consumption from radial drag immediately after departure #18059
  - Fixed invalid error when vehicles with stops are affected by a closingReroute #18070
  - Vehicles with departLane "best" or "best_prob" are no longer inserted on forbidden edges #18077
  - Fixed crash when attempting to load networks with NaN in edge lengths or speeds (now raises an error instead) #18094
  - Fixed invalid driveway foes in moving-block mode #18106
  - Fixed invalid traffic light signal phase when loading simulation state (with WAUT) #18105
  - Fixed deadlock on junction with parallel internal lanes #18115
  - Fixed collision on junction with unusual geometry #5013

- netedit
  - Fixed crash after renaming tlLogic #18116 (regression in 1.27.0)
  - Fixed invalid error message when loading a route with an unknown stopping place #16333
  - TAZs with one shape point no longer writes an invalid center #16845
  - selected connections now remain visible at high zoom when selection scaling is active #17309
  - rerouterDialog now allows to set special destination "terminateRoute" and "keepDestination" in destProbReroute #18072
  - rerouter intervals no longer disappears when editing attribute `edges` in inspect mode #18071
  - Fixed crash after calling undo and 'select parents' #18120
  - Fixed invalid edge removal when using function 'reduce' and having an edge selected together with its lanes #18121
  - Fixed awkward workflow for reducing the network based on edge attributes (i.e. type). It was previously necessary to add junctions to the selection (via a manual 'add parents' step) and easy to mess up connections. Now it works in the same way as the netconvert **--keep-edges...** options #18122

- sumo-gui
  - Fixed invalid color for shown route when activating vehicle id background color (meso only) #18112 (regression in 1.11.0)
  - meso vehicles no do not flicker while waiting in a queue #18045 (regression in 1.27.0)
  - meso vehicles do not overlap while queued on a single lane #18044 (regression in 1.27.0)
  - fixed crash in meso #18100 (regression in 1.27.0)
  - Fixed invalid meso segment markers in network with length/geometry mismatch #18036
  - busStop parameter "waitingDepth" now increases the visual width of the busStop as intended #18080

- meso
  - The default option **--no-internal-links** was changed to 'true' when running with **--mesosim**. This is a soft roll-back of #17842 to avoid #18131. The changed default is intended to be temporary until the model can be fixed to correctly propagate jams over short segments. (regression in 1.27.0)
  - traffic light type "delay_based" (unsupported by meso) now gives a warning #18026
  - fixed unsafe rail insertion #18028
  - fixed invalid rail signal state in network with internal links #6990, #18027

- duarouter
  - Fixed crash when called with **--repair** #18109 (regression in 1.24.0)

- TraCI
  - Fixed reversed driving after calling moveTo on a vehicle that is overtaking through the opposite direction #18051

- tools
  - routeSampler.py: can now load marouter output (routeDistributions) #18079
  - sumolib: getNeighboringEdges and getNeighboringLanes now return consistent results when called with different arguments for `includeJunctions` #18086
  - mapDetectors.py: fixed mapping issues for positions close to a junction coordinate #18085
  - gtfspt.py: several fixes concerning stop placement on partial routes #18099

### Enhancements

- sumo
  - CarFollowModel "Rail', can now include train resistance due to curvature by setting vType attribute `curveResistance="1"`. The underlying Röckl model exposes 5 configuration parameters (i.e. to adapt to different gauges and wheel bases). #18057
  - CarFollowingModels now save their state (VehicleVariables) #18055

- sumo-gui
  - Context menu function 'show cursor geo position in google-maps' now sets a map pin at the cursor position. (existing installations of SUMO must use the Application Settings dialog to change the query string to "https://www.google.com/maps/search/?api=1&query=%lat,%lon&zoom=19") #18114
  - Can now configure the color of parkingAreas and parkingSpaces (also in netedit) #16180

- netconvert
  - Option **--ignore-errors** can now be used to adapt public transport stops and ptlines to a reduced network #18125

- od2trips
  - Added option **--flow-output.poisson** to generate poisson distributed insertions when option **--flow-output** is set. refs #18117

- tools
  - createScreenshotSequence.py: Added option **--relative** which interprets zoom/rotate/offset values relatively to the previous state #17974
  - gtfs2pt.py: keep longer stop when merging stops on the same lane, added option **--access-radius** for adding pedestrian access #17858
  - mapDetectors.py: Added option **--poi-output** for easier debugging
  - mapDetectors.py: now reports mapping errors #18084
  - edgeDataFromFlow.py: added options **--time-format** and **--time-offset** to handle arbitrary timestamp/date formats #18087
  - Added function `sumolib.net.node.getTLSID()` #18124

### Miscellaneous

- Changing the view (mouse move, zoom and pan) are now disabled in gaming mode #11112
- Fixed code signing issues for libsumo on macOS #18021
- Fixed problem when importing libsumo and pyarrow simultaneously on Windows #17324
- Installing libsumo no longer depends on the sumo binaries package #16588
- Added new [Railway scenario tutorial](Tutorials/RailwayScenario.md) #17929

## Version 1.27.0 (21.05.2026)

[Downloads](https://sumo.dlr.de/releases/1.27.0/)

### Bugfixes

- sumo
  - Invalid separator in allow/disallow now results in error instead of warning again (regression in 1.21.0) #17709
  - Fixed bug where vehicles that are blocked from entering a stopping place do not collect enough timeLoss #17914 (regression in 1.26.0)
  - Fixed invalid error when setting option **--device.rerouting.mode 8** #17939 (regression in 1.26.0)
  - Stopping on a long busStop before reaching the designated spot due to jamming now permits passengers to exit if the vehicle is fully within the busStop #17635
  - Fixed invalid parking positions in network with a [length-geometry mismatch](Simulation/Distances.md#length-geometry-mismatch) #17640
  - Fixed bug where imprecise driving caused vehicles to enter a slower lane with excessive speed (this could cause negative timeLoss). #15435
  - Less crashes with parquet output (especially summary output) #17656
  - Fixed invalid error when loading networks with unusual walkingarea shape #17689 (also affected duarouter)
  - Fixed invalid stopping in network with lane-changing prohibition and minor-link-merge #17714
  - Fixed platform dependency in lane changer #17747
  - Rerouters now act according to **device.rerouting.mode** even when vehicles are not equipped with a rerouting device #17815
  - Fixed crash when setting **--default.departlane best** #17854
  - Fixed infinite loop when specifying invalid default depart lane #17850
  - Fixed bug where rerouting after parkingAreaReroute fails to add stops when input contains vias #17892
  - Fixed where vehicles that stop on the end of the lane take one extra step to continue #17916
  - Fixed invalid timeLoss computation for stopping vehicles #17915, #17916
  - Fixed inconsistent behavior of vehicles not stopping in the sublane model when they brake late for not overtaking right #17933
  - Fixed failure when loading routes with edges that have extended ascii characters in their id (also for duarouter) #17935
  - Fixed unsafe insertion at zipper link #17972
  - Option **--aggregate-warnings** is now working for more kinds of warnings #18015
  - Fixed crash in scenarios with bidirectional edges #18009, #18013
  - State-Loading:
    - Fixed invalid signal state when loading from saved state and using WAUT #17675
    - Lanechanging state is now restored after loading #2380
    - Fixed bugs that caused actuated traffic lights to differ in behavior after loading state #17849
    - Fixed miscellaneous bugs that were causing simulations to diverge after loading state #17532, #17887, #17889, #17895, #17897, #17902, #17900, #17920, #17921
    - Past stops are now present in vehroute output after loading state #17886
    - Fixed superfluous startPos, endPos in vehroute-output after loading state #17888
    - Fixed error when loading state with persons that were saved during an access stage #17896
    - Fixed invalid number of aborted rides after loading state #18011
    - Fixed bug where simulation with loaded waiting persons did not terminate #18017
  - Taxis:
    - Fixed invalid estimation of pickup-traveltime during taxi dispatch #17631, #17629
    - Fixed failure to group taxi passengers when the dispatch-period is low #17644
    - Fixed invalid taxi device warnings #17864
    - Fixed failure in stop assignment #17893
    - Taxis no longer block the road when idling if their passenger stops are defined as not-parking #17904
    - Fixed unsafe insertion before junction when using idle-algorithm *randomCircling* #17973
  - Railways:
    - Fixed crash when loading rail signal on road #17847 (regression in 1.22.0)
    - Fixed invalid driveWay foes in moving-block mode #17623, #17683, #71684
    - Fixed invalid driveway assignment involving uncontrolled links at complex junctions of type rail_signal #17681
    - Fixed invalid error when loading railway state #17796
    - Fixed train collision #17821
    - Fixed deadlock when multiple vehicles approach the same siding #17834
    - Fixed deadlock caused by missing foe driveway #17835
    - Fixed deadlock because vehicle is assigned to the wrong subDriveway #17925
    - Rail signals on shared lanes are now working regardless of permissions #17848
    - Cars that share lanes with tram no longer activate rail signals #17862


- sumo-gui
  - Fixed missing text in lane and vehicle dialogs (lane permissions, stop attributes and current driveways) #17700 (regression in 1.21.0)
  - Fixed crash when drawing persons #17616
  - Fixed rare crash when vehicle parameter dialog is open while a vehicle exits the simulation #17637
  - Fixed crash in simulation with rerouting and sorted vehroute-output #17918
  - Fixed invalid lane color when switching from (meso) segment colors to functional color (i.e. TAZ) #17704
  - Shift-click to select lanes now reliably activates edge annotations that are restricted to "only for selected" #17734
  - Fixed misleading rail signal visualization when trams share a multi-lane road with cars #17846
  - Fixed bug where fcd-output differs from non-gui simulation after loading state #17894

- netedit
  - Adding a "smart" next phase in the TLS editor now works even if a program has only a single phase #17680 (regression in 1.6.0)
  - background color for busStop id/name labels is now working #17965 (regression in 1.8.0)
  - Walkingareas no longer intercept clicks #17794 (regression in 1.14.0)
  - Fixed redundant network computation on saving #17881 (regression in 1.16.0)
  - Editing custom lane and junction shapes on top of edges is working again #17806 (regression in 1.20.0)
  - Clicks on invisible edges are ignored again #17762 (regression in 1.20.0)
  - edgedata mode: clicking on intervals works again #17686 (regression in 1.22.0)
  - It is now possible to select edges that belong to a TAZ using selection mode #17701 (regression in 1.22.0)
  - taz mode: clicking edge for membership toggle works again #17697 (regression in 1.23.0)
  - Errors when loading additionals from the command line, are now visible in the message window again #17819 (regression in 1.23.0)
  - Fixed crash when setting option **--railway.signal.permit-unsignalized** to an invalid value #17983 (regression in 1.23.0)
  - python tool dialogs now permit selecting multiple files #17615, #17619 (regression in 1.25.0)
  - Fixed crash when calling python tool and using the 'back' button #17618, #17940 (regression in 1.25.0)
  - Fixed crash after deleting an object from a group of overlapped objects #17795 (regression in 1.25.0)
  - Saving of loaded unmodified additionals to a new file name is working again #17814 (regression in 1.26.0)
  - The network file name shows up in the window title again #17662 (regression in 1.26.0)
  - Fixed failure to load sumocfg in subfolder from command line #17673 (regression in 1.26.0)
  - Fixed invalid default extension when saving plain-xml #17778 (regression in 1.26.0)
  - Fixed invalid save-sumocfg button state after saving the sumocfg #17938 (regression in 1.26.0)
  - Transparent junctions are no longer drawn as white #17751
  - Fixed invalid error when loading stop that ends on lane end #17818
  - Custom Shape color gui setting now takes effect #17828
  - Fixed bug where deleting connections from a multi-lane turn could create an invalid network #17876
  - Setting log output file in sumo options editor is now working #17948
  - Defining multiple files in sumocfg options editor (i.e. additional-files) is now working #17949
  - Fixed problems when setting vehicle attribute departEdge / arrivalEdge #17967
  - Fixed crash when defining trip between junctions with stop #17488
  - Disabling randomTrips options checkbox 'validate' now takes effect #17979
  - vehicle stops are no longer visible in network mode #17899
  - Function *split edge* now takes into account current *front element* #17738
  - Fixed crash when adding and deleting lane types #17315
  - Added missing options for netdiff tool #17531
  - Trips between junctions are now correctly drawn when setting toggle "draw vehicles spread" #17999


- netconvert
  - Fixed superfluous bidi-edges when repairing ptLine #17754 (regression in 1.26.0)
  - NEMA computation now works for 4-arm junction without right-turns (also affects some signal plans of non-NEMA junctions) #17610
  - Zipper junctions no longer feature internal junctions (which could cause deadlock in the simulation) #17650
  - Fixed interpretation of some geo-projection strings #17655
  - Fixed invalid connections in visum import (non-German version) #17660
  - Fixed invalid edge permissions in visum import #17659
  - Fixed invalid changes to loaded edge attributes when patching edge type #17678
  - Fixed invalid permissions in OSM import when bicycles are explicitly forbidden on a pedestrian path #17691
  - Fixed bug where config options were ignored when contrary to options set in the .net.xml #17703
  - Fixed bug where the node type of a `<join>` element was ignored and replaced by "traffic_light" #17732
  - Fixed excessive shifting from **--geometry.avoid-overlap** #17772
  - No longer adding rail signals at network fringe with option **--railway.signal.guess.by-stops** #17779
  - Fixed missing line annotations for added reverse stops #17787
  - OSM: interpretation of railway tag 'highspeed' no longer breaks rail connectivity #17748
  - OSM: fixed invalid spreadType of one-way roads when setting **--default.spreadtype=roadCenter** #17755
  - OSM: fixed bug that was causing invalid rail signals to be generated #17781
  - OSM: fixed invalid distances (kilometrage) #17784
  - OSM: fixed invalid spreadType right in rail network #17823

- meso
  - Fixed bug that prevented taxi simulation from terminating #17908 (regression in 1.13.0)
  - Parking vehicles that cannot enter the road now collect waitingTime #17797
  - Fixed crash when loading state with parked vehicle #17805
  - Fixed crash in rail simulation after teleport #17836

- duarouter
  - Fixed invalid vehicle departure times when defining poisson flow (very noticeable at low rate) #17663
  - Using options **--skip-new-routes --ignore-errors** no longer writes invalid routes #17726
  - Vehicle attributes `departEdge` and `arrivalEdge` are now updated when repairing route #17763
  - Fixed invalid error when using algorithm 'CH' and repairing routes #17927


- TraCI
  - `trafficlight.getSpentDuration` now works correctly after calling `setRedYellowGreenState` #17598
  - Fixed bug where `vehicle.insertStop` shortens looped route #17741
  - Fixed bug where `vehicle.insertStop` ignores nextStopIndex for looped route that stops repeatedly on the same edge #17718

- tools
  - gtfs2pt.py: fixed invalid error when block_id is missing #17750 (regression in 1.26.0)
  - gtfs2pt.py: fixed missing rail edges when mapping routes #17749
  - gtfs2pt.py: fixed invalid output when gtfs input contains double hyphen in stop name #17791
  - gtfs2pt.py: fixed invalid stop mapping on looped route #17953
  - osmWebWizard.py: fixed various platform issues that prevent running. #17503
  - osmWebWizard.py: starting two instances at the same time is now working #16663
  - osmWebWizard.py: fixed bug that was causing OSM data download to fail #17941
  - patchRailConflicts.py: no longer declaring rail signals that do not control any links #17588
  - patchRailConflicts.py: now works for mixed-permission networks (i.e. tram on road) #17682
  - plotXMLAttributes.py: fixed missing labels on barplots with a non-numerical axis #17611
  - countEdgeUsage.py: fixed interpretation of (expected) poisson flow count #17657
  - countEdgeUsage.py: now returns fractional counts for random flows (very noticeable at low rate) #17664
  - netdiff.py: now handles arbitrary network file names, now includes modified edge type in diff. #17676
  - generateRerouters.py: fixed crash when trying to close edges that do not permit vClass #17706
  - generateRerouters.py: fixed invalid placement of notification edges #17707
  - generateRerouters.py: fixed invalid allow / disallow in output when list of vClasses is given #17710
  - remap_additionals.py: fixed crash when object has no position attribute #17711
  - edgeDataDiff.py: fixed crash on empty interval #17715
  - edgeDataDiff.py: fixed invalid output when inputs have different interval times #17716
  - sumolib.net.getShortestPath: fixed bug where no path was found when a route had to loop back to the starting edge #17759
  - generateStationEdges.py: Fixed invalid output when stops have spaces in their name #17932
  - createScreenshotSequence.py can now handle human-readable time #17964
  - net2geojson.py now writes valid polygons (i.e. w.r.t. orientation) #15295


### Enhancements

- sumo
  - Cars no longer enter a bidi-edge if it is occupied or already being approached from a higher-priority road #10941
  - parkingAreas with `onRoad="true"` are now filled from the downstream end if overtaking is not possible (i.e. on rails) #17627
  - Added parkingArea attribute `reservable` ({{DT_BOOL}}) which prevents multiple vehicles from targeting the same spot when [cruising for parking](Simulation/Rerouter.md#rerouting_to_an_alternative_parking_area) #17628
  - carFollowModel *ACC* now supports driverstate device (but it is only active when setting vType attribute `applyDriverState="1"`) #17633
  - Option **--vtk-output** now supports writing data at sub-second simulation step-length #17645
  - edgeData and laneData-output now support attribute `excludeEmpty="modified"` which writes unused edges but only if their speed was modified with calibrators or variableSpeedSigns. #17587
  - fcd-output now supports attribute `stopDelay` #17767
  - fcd-output now supports attributes `speedVec` and `accelerationVec` which write speed and acceleration as 2-dimensional vectors corresponding to the x and y axes #17877
  - fcd-output now supports attribute `speedRelative` (can also be activated by option **--fcd-output.speed-relative**) #17234
  - The symbolic departSpeed values "desired", "speedLimit", "last" and "avg" now automatically adjust to upcoming stops and intersections #17851
  - Stop-output now includes the optional attribute 'state' to distinguish waypoints and skipped on-demand stops #17872
  - Stop-output now includes actType if non-empty #17891
  - Added option **--fcd-output.utm** which writes raw UTM coordinates when simulating in geo-referenced networks #17878
  - When option **--vehroute-output.cost** is set, attribute `savings` now reports the detour cost for a closingReroute #17924
  - Actuated tls with custom conditions now supports expression `p:DETID` to retrieve the public transport delay of vehicles on the detector #17229
  - Bus stops can now be configured to avoid overtaking on the right if a bus is on it #17933
  - Taxis:
    - Intermodal routing now works with taxis of arbitrary vClass. The vClasses that are used for routing depend on all the vehicles with taxi device previously loaded. The default can be set with option **--device.taxi.vclasses** (default *taxi*) #9812
    - Taxis with idle algorithm `taxistand` now advance in queue when parking with `onRoad="true"` and overtaking is not possible #17632
    - Added taxi param `<param key="device.taxi.swapGroup" value="<GROUP_NAME>"/>` which permits idle taxis to receive dispatch tasks before pickup is complete from other taxis in the same swapGroup if that would reduce time to pickup #17639
    - Saving and loading state is now supported for taxi simulation #17874

- meso
  - When the loaded network has internal links they are used instead of jumping across intersections (legacy behavior can be enabled with sumo option **--no-internal-links**) #17842
  - edge-type specific meso parameters now support `edgeLength` #17582
  - now supporting battery device #13843
  - tripinfo-output now tracks waitingCount #17799

- netedit
  - Edge attribute routingType is now supported #17095
  - Element context menu for multiple objects at the same spot now shows selection status (also in sumo-gui) #17731
  - Phase attribute "next" automatically updates when adding new phases #16488
  - Added 18 more tools to the menu #17950

- sumo-gui
  - traffic lights now have a higher right-click priority than busstops #17761
  - Made route and locomotive coloring brighter to improve visibility #17859

- netconvert
  - Now importing geo-projection from visum networks #17658
  - visum import now supports option **--type-files** for loading custom interpretation of permissions for TSys codes #17659
  - connection files (*.con.xml) now support attribute `reset="true"` to trigger connection guessing when patching a network #17668
  - Element `<join>` (in *.nod.xml*) now supports attribute `reset` to force recomputation of all connections at the new node. Also added option **--junctions.join-reset** which triggers recomputation of all connections at all joins #17733
  - Added option **--default.junctions.type** to override type-guessing when types are not defined in the input. This option also applies to junctions created in netedit #17736
  - Added option **--railway.topology.ptline-priority** to set railway routingType from ptlines #17558
  - Added option **--railway.signal.guess.by-stops.split** to optionally split edges when setting **--railway.signals.guess.by-stops**. The default behavior of **--railway.signals.guess.by-stops** was changed to allow direct control of switches to ensure smooth operations on single tracks. The new option splits at the stop to give sufficient overlap (Durchrutschweg). #15820
  - OSM: Improved geometry when adding opposite direction bikepath #17699
  - OSM: Improved interpretation of tag `oneway=no` in connection with rail (especially tram) #17690
  - OSM networks now assign routingType *narrow* to one-lane edges to permit post-processing and [routing](Simulation/Routing.md#routing_by_travel_time_and_routingtype) or capacity adaptations. #17661
  - OSM: the railway routingType is now set based on tag `railway:preferred_direction` #17774
  - OSM: tag `placement` is now supported for better geometry of one-way roads #17728
  - OSM: adding more bidi edges based on signal direction #17782
  - OSM: deriving more bidi edges from maxspeed:backward #17785

- duarouter
  - Option **--mapmatch.junctions** now automatically sets option **--junction.taz** #17688


- TraCI
  - Added function `vehicle.getReferenceDistance` to retrieve the position of the vehicle in the underlying [linear reference system](Simulation/Distances.md#defining_and_using_linear_coordinates) #10572

- tools
  - osmWebWizard.py: now automatically saves osmGet configuration for easier updating of a scenario #17570
  - osmWebWizard.py: now permits selection of public transport modes to import #8628
  - osmWebWizard.py: now permits setting a 'verbose' checkbox which gets forwarded to all applications #17573
  - osmWebWizard.py: adds menu for changing the tileset (i.e. OpenTopoMap and öpnvkarte / public transport) #17746
  - osmGet.py: now attempts to download again after timeout and tries to use proxies (also affects osmWebWizard) #17597
  - plotXMLAttributes.py: added option **--join** to configure the separator when joining values or labels #17612
  - generateStationEdges.py: added option **--join-stations** to generate a single access edge for all stops with the same name #17625
  - generateStationEdges.py: added option **--build** to automatically create the extended network #13383
  - visum_convertXMLRoutes.py: added option **--trips** to write unvalidated trips #17666
  - visum_convertXMLRoutes.py: now uses demand time range when interpreting volume #17667
  - countEdgeUsage.py: Now writes option header and supports .gz output #17685
  - generateRerouters.py: Added option **--terminate-unreachable** to configure behavior for unreachable destinations #17708
  - routeSampler.py: Added option **--keep-attributes** to preserve vehicle attributes loaded from route input including departure time (unless the route of that vehicle is used more than once) #16114
  - routeSampler.py: Added option **--timeline** to interpret loaded data intervals that are longer than the **--interval** time #17863
  - routeSampler.py: Now supports **--mismatch-output** for edgeRelations with `via` #17884
  - routeSampler: Added option **--merge-strategy** to configure handling of overlapping data sets #17871
  - patchRailConflicts.py: Added option **--split-offset** which splits rail edges before traffic_light junctions if these junctions also have a rail conflict #17740
  - [instantOutDiff.py](Tools/Output.md#instantoutdiffpy): added tool for comparing instantInductionLoop output from two simulation runs #16524
  - [tls_analyzeSplit.py](Tools/tls.md#tls_analyzesplitpy): added tool to analyze green split of static signal plans (or plan-like logs of dynamic plans) #17730
  - sumolib.net.getOptimalPath now uses caching by default (configurable with `readNet` attribute `maxcache`) and runs much faster in one-to-many routings (i.e. gtfs2pty.py). #17753
  - gtfs2pt.py: Added option **--remove-detour-factor** to filter out trips with implausible routes #17757
  - gtfs2pt.py: Added option **--rail-priority-factor** to consider routingType when mapmatching railways #17560
  - gtfs2pt.py: Added option **--poi-output** to visualize loaded stop coordinates as pois #17812
  - gtfs2pt.py: Added option **--distance-penalty** which makes the (exponent) of the penalty for matching accuracy configurable. The penalty is now also active when using option **--stops** #17813
  - gtfs2pt.py: Added option **--join-blocks** to import circulations (block_id) #17541
  - gtfs2pt.py: Added option **--parking-threshold** to remove vehicles from roads/tracks if they have consecutive stops in the same location with a long in-between time #17960
  - [patchRailPriorities.py](Tools/Railways.md#patchrailprioritiespy): added tool to patch edge routingType in rail networks (and optionally add stops and signals) to ensure smooth operations on single track lines with passing loops. This tools works well as a preparatory stage before **gtfs2pt.py** #17766
  - randomTrips.py: Added option **--persontrip.modes** to simplify persontrip definition #16472
  - randomTrips.py: Added option **--threads** to speed up validation. Uses half the number of available cpus by default #17980
  - addStops2Routes.py: Added option **--length** to define stops that permit a larger valid area for being reached. #18001
  - addStops2Routes.py: Added options **--edges** to restrict the set of edges used for stopping and option **--color** to change the color of stopping vehicles. #17856
  - tileGet.py now supports reprojection to UTM and stitching of the downloaded tiles #14641 #17789

### Miscellaneous

- The default values for options **--default.departspeed** was changed from "0" to "avg". Also, the default of option **--default.departlane** was changed from "first" to "best_prob". This generally leads to higher insertion flow and using all available lanes. #16888
- Simulation of railway-taxis with vClass "taxi" no longer triggers rail signals (this is a consequence of #17862). Instead railway-taxis can now be defined as vClass "rail" and taxi behavior will work as expected (#9812). Alternatively, option **--railsignal.default-classes taxi** can be set to enable rail signal switching for vClass "taxi".
- no more HTML tables in the docs
- the build configuration now uses consistently options like ENABLE_FOX to enable or disable optional features #17677
- Option **--netstate-dump** (also known as raw dump) is now deprecated. fcd-output has been upgraded to permit all attributes formerly only available in netstate dump. #16882
- The OpenStreetMap Attribution of OSMWebWizard is no longer hidden behind the sidebar #17743
- Added link to [A Free Educational Course Based on SUMO](Tutorials/index.md#external_courses_and_tutorials) #17742
- The python modules [sumolib](https://sumo.dlr.de/pydoc/sumolib.html) and [traci](https://sumo.dlr.de/pydoc/traci.html) have now pydoc documentation.
- The python module SUMOPy was superseded by hybridPY which extends the functionality and supports python 3 #17365
- The maximum Parquet/Arrow version to use is 23.0, newer versions require a newer compiler which needs to be enabled explicitly at build time


## Version 1.26.0 (29.01.2026)

[Downloads](https://sumo.dlr.de/releases/1.26.0/)

### Bugfixes

- sumo
  - Fixed deadlock in roundabout #17330 (regression in 1.24.0)
  - Fixed inconsistent computation of attribute flow in edgeData output #17349
  - Fixed invalid braking when trying to avoid junction blockage #17318
  - Fixed inconsistent lane-changing inside roundabout while on an internal lane #17336
  - Fixed emergency braking in roundabout #17306
  - Fixed invalid warning after train rerouting #17343
  - Fixed problems when configuring calibrator with period > 1 (period now truncated to 1) #6589, #17371
  - Fixed invalid error about stops when configuring vehicles to ignore temporary permission changes #17380
  - Fixed unsafe sublane-change due to missed neighbor vehicles #17388
  - Fixed invalid expected sublane speeds at lane split with forbidden connections #17390
  - Fixed failure to return from outside lane bounds after lane width change in the sublane model #17383
  - Fixed collisions involving pedestrian crossings #17385
  - Fixed invalid braking after lane change #17408
  - Fixed bug where vehicles block each others lane change #10763
  - Fixed right-of-way violation when entering roundabout #17409
  - Fixed invalid braking at intersection with sublane model #17410
  - Fixed unsafe lane-changing ahead of roundabout #17411
  - Fixed broken vehicle flows where total vehicle count overflows a 32-bit integer #17396
  - A closingReroute with configured permissions no longer affects vehicle with an unaffected vehicle class #17426
  - Fixed missing railsignal vehicle-events on sub-driveways #17442
  - Fixed unsafe train insertion when driveways start and end in the middle of the block #17453
  - Fixed missing driveway foes when a sequence of bidi-edges is interrupted by a unidirectional edge #17367
  - Fixed bug where pedestrian walks into vehicle #17462
  - Fixed unsafe lookahead time when computing crossing conflicts between vehicles and pedestrians (now attribute `jmTimegapMinor` takes effect) #17463
  - vehicles approaching a non-priority crossing no longer yield unless a person steps onto the crossing #17465
  - Fixed infinite traffic from poisson flow at specific random seeds #17468
  - Fixed inconsistency where a route with a single edge and departPos > arrivalPos causes no error on loading but rerouting (now results in a warning) #10246
  - Fixed invalid error when combining option **--device.rerouting.mode** with taz-routing #17490
  - Fixed undefined behavior when computing route cost between taz #17489
  - Fixed missing events when vehicle is inserted on `<instantInductionLoop>` #17510
  - Fixed crash when running rail signal simulation with **--tls.all-off** #17516
  - Fixed bug where vehicle stops despite stop attribute `onDemand` when there is no demand #17523
  - Fixed invalid default stop startPos if endPos is defined as negative #17522
  - Fixed unsafe train insertion when combining rail signals with traffic lights #17546, #17547
  - Fixed invalid vehicle mass for personTrip with car #17551
  - Fixed non-deterministic moving-block simulation #17557
  - Fixed invalid signal state when using WAUT and loading state #17526
  - Fixed unsave signal state if a junction where rail lines cross is defined as rail_signal #17580

- netedit
  - lane selection count now updates when selecting with shift-click #17394 (regression in 1.11.0)
  - In move mode, grabbed and merged geometry points are indicated again (with contour instead of color) #17032 (regression in 1.20.0)
  - Fixed crash in calibrator dialog #17398 (regression in 1.25.0)
  - Merging junctions in move mode is working again #17358 (regression in 1.25.0)
  - Creating calibrator flows is working again #17399 (regression in 1.25.0)
  - No longer saving an invalid network when edges from prohibition elements are deleted #17331
  - selection scaling now work for tazRelations #17382
  - Remove some unsupported combinations of taz/junctions for rides, transport, and tranships #17414
  - Fixed bug where paths in the configuration were absolute when they should have been relative #17446
  - Fixed problem when locking lanes #17514
  - Trying to load waypoints with triggers now issues a warning #17534
  - Fixed visualization of parkingArea with onRoad=true or lefthand=true #17499, #17538

- sumo-gui
  - saving selection to file no longer uses **--output-prefix** #17368
  - fixed crash when tracking a vehicle which already left #17472
  - Fixed invalid positioning of parking spaces #17478
  - Fixed crash when person performs a jump #17506
  - Fixed invalid color when vehicle passes a waypoint and coloring *by speed* is active #17524

- netconvert
  - Fixed crash when removing traffic light crossing via xml input #17515
  - Negative split pos is now relative to custom edge length #17527
  - Fixed invalid handling custom edge length when splitting at an existing node #17528
  - Split at position 0 now sets node type #17533
  - Elements written with **--ptstop-output** are now assigned as trainStop where appropriate #17535
  - Elements written with **--ptstop-output** now preserve their 'lines' attribute #17530
  - Fixed invalid busStop direction in ptline-output #17537
  - Fixed invalid ptlines with option --ptstop-output.no-bidi #17571


- duarouter
  - Fixed crash when loading invalid routes with option **--skip-new-routes** and **--ignore-errors** #17348 (regression in 1.25.0)
  - Option **--ignore-errors** now works when origin or destination are prohibited by option **--restriction-params** #17387
  - Any routes that are repaired with option **--repair** no longer trigger an error (and thus do not require option **--ignore-errors** anymore) #17369
  - Fixed invalid route when two stops on the same edge require looping back #17484
  - Fixed invalid route when departPos > arrivalPos and from=to #17482
  - stop arrival times for flows are now shifted #17504

- TraCI / Libsumo
  - function traci.vehicle.rerouteParkingArea now finds looped route from the current edge #17353
  - libsumo macOS wheels work again #15945

- tools
  - osmGet.py: fixed missing road nodes when using option **--shapes** #17293 (regression in 1.20.0)
  - netdiff.py: fixed crash involving removed `<neigh>` attribute #17345
  - generateRerouters.py: Fixed invalid output when no detours are possible #17361
  - generateRerouters.py: now find notification edges for consecutive closed edges #17360
  - tazRel2POI.py: fixed invalid error on skipped taz #17379
  - countEdgeUsage.py: Fixed invalid count for vehroute-output involving replaced routes #17401
  - sumolib.xml.parse_fast: No longer yields records for element names that start with the same string as the requested element #17403
  - gtfs2pt.py: Fixed bug that was causing invalid stop assignments and large detours #17540
  - driveways2poly.py: fixed crash on rail signals without links #17550
  - remap_additionals.py: fixed bug where wrong edge was picked among parallel edges #17556

- Options **--output-prefix** and **--output-suffix** can now be freely combined #17545

### Enhancements

- sumo
  - Routing with randomized weights (**--weights.random-factor**) is now stable with respect to network changes, vehicle composition and state loading. The random noise for each edge only depends on the random seed and vehicle id (also applies to duarouter). If thew new option **--weights.random-factor.dynamic** is set, the randomness in the simulation also varies over time. #17325
  - The new option **--output-suffix** can be used to modify the names of all output files (similar to **--output-prefix**). The suffix will be inserted right before the file name extension. #17338
  - edgeData output definitions now support attribute `aggregate="taz"` which will aggregated data within each loaded taz definition #11104
  - Added option shortcut **-m** for **--edgedata-files** #17400
  - A warning is now given when loading personTrips with mode "public" and no public transport was loaded #2825
  - Departure on closed edge with option to ignore transient permissions (**--device.rerouting.mode 8**) now delays departure instead of raising an error #17461
  - ChargingStation attribute `totalPower` can now be used to limit the total power when charging multiple vehicles at the same time. #17173
  - Timeloss is now discounted when braking/accelerating for planned stops. Thus, a punctual public transport vehicle does not have any timeLoss #5287
  - Tram simulation
    - Tram simulation now defaults to moving-block mode. This can be configured with the new option **--railsignal.moving-block-default-classes** #17542
    - Train insertion in moving-block mode ignores zipper conflicts to improve operations where when rail signals are sparse #17544
    - Rail signals in moving block mode ignore zipper conflicts if they are beyond 200m (configurable with new option **--railsignal.moving-block.max-dist**) #17542

- netedit
  - Automatically sets sumo option **--junction-taz** if at least one vehicle is configured to start/end at a junction #17405
  - The written sumocfg now tracks network file name changes #17314
  - Configurations with unsupported options can now be loaded with warnings instead of errors #17445
  - Added support for junction attribute 'roundabout' #17271

- duarouter
  - The speedFactor configured in a vehicle, trip or flow is now taken into account when computing costs #17424
  - Added option **--max-traveltime** which lets routing fail if traveling takes too long #17422
  - Rerouters with element `closingReroute` can now be loaded from an **--additional-file** to influence routing #12501
  - Rerouters with element `closingLaneReroute` can now be loaded from an **--additional-file** to influence routing #17428
  - consistency of stops and vias is now checked #17485

- netconvert
  - now keeps more stops from OSM despite minor data errors #17575

- TraCI
  - function traci.simulation.findRoute now supports optional attributes departPos, arrivalPos #17352
  - `traci.vehicle.setSpeedMode` bit 2 (ignoring deceleration constraints) now also applies when validating deceleration for `traci.vehicle.setStop` #17477
  - traci and libsumo python libraries now provide the standard __version__ attribute #17366

- tools
  - attributeCompare.py: Now supports special id-attribute \@FILE #17334
  - [visum_convertXMLRoutes.py](Tools/Import/VISUM.md#visum_convertxmlroutespy): new tool for importing VISUM routes file #17347
  - generateRerouters.py: Added option **--closed-edges.input-file** for loading edges to close from a selection file #17359
  - generateRerouters.py: major speed-up #17362
  - tazRel2POI.py: Added option **--reference-taz** to allow filtering relations to those that interact with a specific taz #17375
  - tazRel2POI.py: supports multiple taz input files #17378
  - route2OD.py: supports separating multiple input files with ',' #17377
  - edgesInDistricts.py: now supports geo polygons #17376
  - edgeDataDiff.py: now include mean_abs in output #17404
  - generateDetectors.py: supports generating nextEdges attribute #17509
  - addStops2Routes.py: allows placing stops on vias #14818
  - filterElements.py: Added option **--remove-parent** which filters parent element based on child attributes #17539
  - gtfs2pt.py: now warns about large detours (i.e. implausible  routes) #17567
  - patchRailConflicts.py: new tool for adding tram rail signals

### Miscellaneous

- Fixed invalid meta data in python wheels
- Started Korean Language translation #17420
- add manylinux_2_28 support #16771
- dlr-navteq output no longer defaults to option **--numerical-ids** #17520
- It is no longer possible to end a rail_signal block with a traffic light (this was found to be unsafe in the context of single-track operations). Both types of signaling should only ever be combined in tram simulation which defaults to moving block so no adverse effects are expected #17542
- the default download location for the nightly wheels changed to https://sumo.dlr.de/daily/ciwheels


## Older Versions

- [Changes to versions 1.22.0, 1.23.0, 1.23.1, 1.24.0 and 1.25.0 (2025 releases)](ChangeLog/Changes_in_2025_releases.md)
- [Changes to versions 1.20.0 and 1.21.0 (2024 releases)](ChangeLog/Changes_in_2024_releases.md)
- [Changes to versions 1.16.0, 1.17.0, 1.18.0 and 1.19.0 (2023 releases)](ChangeLog/Changes_in_2023_releases.md)
- [Changes to versions 1.12.0, 1.13.0, 1.14.0, 1.14.1 and 1.15.0 (2022 releases)](ChangeLog/Changes_in_2022_releases.md)
- [Changes to versions 1.9.0, 1.9.1, 1.9.2, 1.10.0 and 1.11.0 (2021 releases)](ChangeLog/Changes_in_2021_releases.md)
- [Changes to versions 1.5.0, 1.6.0, 1.7.0 and 1.8.0 (2020 releases)](ChangeLog/Changes_in_2020_releases.md)
- [Changes to versions 1.2.0, 1.3.0, 1.3.1 and 1.4.0 (2019 releases)](ChangeLog/Changes_in_2019_releases.md)
- [Changes to versions 1.0.0, 1.0.1 and 1.1.0 (2018 releases)](ChangeLog/Changes_in_2018_releases.md)
- [Changes to versions 0.29.0, 0.30.0, 0.31.0 and 0.32.0 (2017 releases)](ChangeLog/Changes_in_2017_releases.md)
- [Changes to versions 0.26.0, 0.27.0, 0.27.1 and 0.28.0 (2016 releases)](ChangeLog/Changes_in_2016_releases.md)
- [Changes to versions 0.23.0, 0.24.0 and 0.25.0 (2015 releases)](ChangeLog/Changes_in_2015_releases.md)
- [Changes to versions 0.20.0, 0.21.0 and 0.22.0 (2014 releases)](ChangeLog/Changes_in_2014_releases.md)
- [Changes to versions 0.17.0, 0.17.1, 0.18.0 and 0.19.0 (2013 releases)](ChangeLog/Changes_in_2013_releases.md)
- [Changes to versions 0.14.0, 0.15.0 and 0.16.0 (2012 releases)](ChangeLog/Changes_in_2012_releases.md)
- [Changes to versions 0.12.3, 0.13.0 and 0.13.1 (2011 releases)](ChangeLog/Changes_in_2011_releases.md)
- [Changes to versions 0.12.0, 0.12.1 and 0.12.2 (2010 releases)](ChangeLog/Changes_in_2010_releases.md)
- [Changes to versions 0.10.0, 0.10.1, 0.10.2, 0.10.3, 0.11.0 and 0.11.1 (2009 releases)](ChangeLog/Changes_in_2009_releases.md)
- [Changes in versions 0.9.0 up to 0.9.10](ChangeLog/Changes_from_version_0.9.0_up_to_0.9.10.md)
- [Changes in versions pre0.8 up to 0.8.3](ChangeLog/Changes_from_version_pre0.8_up_to_0.8.3.md)
