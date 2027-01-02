---
title: WaitingOutput
---

## Instantiating within the Simulation

Waiting output records every unplanned waiting episode experienced by a vehicle together with its cause and blocking traffic object. Activate this output by setting the option **--waiting-output** {{DT_FILE}} on the command line or in a *.sumocfg* file. Set **--waiting-output.write-unfinished** to include waiting episodes that remain active when the simulation ends.

## Generated Output

The output file uses the following XML structure:

```xml
<waitings>
    <waiting id="..." type="..." lane="..." pos="..." started="..." ended="..." duration="..." reason="..." blocker="..." tl="..."/>
    ...
</waitings>
```

The following attributes are written for each waiting episode:

| Name | Type | Description |
| --- | --- | --- |
| id | (vehicle) id | The ID of the waiting vehicle |
| type | (type) id | The vehicle type ID of the waiting vehicle |
| lane | id (optional) | The lane where the waiting episode started (microscopic simulation) |
| edge | id (optional) | The edge where the waiting episode started (mesoscopic simulation) |
| pos | double | The longitudinal position on the lane or edge where waiting started |
| started | time (s) | The simulation time when the waiting episode started |
| ended | time (s) | The simulation time when waiting ended, or `-1` if still active at simulation end |
| duration | time (s) | The elapsed duration of the waiting episode |
| reason | string | The primary waiting reason (`redLight`, `railSignal`, `minorLink`, `queued`, `stoppedVehicle`, `pedestrian`, `wrongLane`, `laneChange`, `stoppingPlace`, `parkingEgress`, `traci`, `speedLimit`, or `unknown`) |
| blocker | id (optional) | The ID of the blocking vehicle or pedestrian when applicable, forming a dependency graph across waiting episodes |
| tl | id (optional) | The ID of the controlling traffic light or rail signal when `reason` is `redLight` or `railSignal` |
