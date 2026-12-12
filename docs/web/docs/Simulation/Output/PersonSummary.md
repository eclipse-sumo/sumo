---
title: PersonSummary
---

This output contains the simulation-wide number of person that are
loaded, inserted, running, waiting to be inserted, have reached their
destination and how many persons are traveling in which modes.

## Instantiating within the Simulation

You can force the simulation to generate this output using **--person-summary-output** {{DT_FILE}}.

## Generated Output

SUMO writes one record for each reported simulation step. This example shows five passengers traveling by five different modes.

```xml
<personSummary>
    <step time="0.00" loaded="5" inserted="5" walking="0" waitingForRide="0" riding="5"
          bus="1" train="1" taxi="1" car="1" bike="1" stopping="0" jammed="0" ended="0"
          arrived="0" teleports="0" discarded="0"/>
</personSummary>
```

The ride counts use the same travel modes as the trip statistics. A bicycle counts as a bike regardless of its line. Other vehicles without a line count as cars. Among vehicles with a line, rail vehicles count as trains, taxis count as taxis, and other vehicles count as buses.

| Name              | Type                 | Description                                                                                                                                                             |
| ----------------- | -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| time              | (simulation) seconds | The time step described by the entry                                                                                                                                    |
| loaded            | \#                   | Number of persons that were loaded into the simulation so far (including reported time step)                                                                           |
| inserted          | \#                   | Number of persons inserted so far (including reported time step)                                                                                                       |
| walking           | \#                   | Number of persons that are walking within the reported time step                                                                                                      |
| waitingForRide    | \#                   | Number of persons which are waiting for a vehicle ride within the reported step
| riding            | \#                   | Number of persons riding vehicles in this step
| bus               | \#                   | Number riding buses or other scheduled road vehicles
| train             | \#                   | Number riding rail vehicles with a line
| taxi              | \#                   | Number riding taxis with a line
| car               | \#                   | Number riding private vehicles
| bike              | \#                   | Number riding bicycles
| stopping          | \#                   | Number of persons which are stopped for a specified duration within the reported step
| jammed            | \#                   | The number of persons that were jammed since the start of the simulation
| ended             | \#                   | Number of persons that have reached their destination so far or that were otherwise removed from the simulation (including reported time step)                         |
| arrived           | \#                   | Number of persons that have reached their destination so far                                                                                                           |
| duration          | ms                   | The computation time for that simulation step in milliseconds).                                                                                                         |
