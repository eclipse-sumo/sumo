---
title: Induction Loop Value Retrieval
---

## Command 0xa0: Get Induction Loop Variable

|  ubyte   |      string       |
| :------: | :---------------: |
| Variable | Induction Loop ID |

Asks for the value of a certain variable of the named [induction loop
(e1
detector)](../Simulation/Output/Induction_Loops_Detectors_(E1).md).
The value returned is the state of the asked variable/value within the
last simulation step. Please note that for asking values from your
detectors [you have to define
them](../Simulation/Output/Induction_Loops_Detectors_(E1).md)
within an {{AdditionalFile}} and load them at the start of the simulation. Set
`period` to define the interval length for interval queries. Use `file="NUL"`
to query the detector without writing its output to a file.

The following variable values can be retrieved, the type of the return
value is also shown in the table.

<center>
**Overview Retrievable Induction Loop Variables**
</center>

| Variable                                     | ValueType           | Description       | [Python Method](../TraCI/Interfacing_TraCI_from_Python.md)     |
| -------------------------------------------- | ------------------- | ----------------- | -------------------------------------------------------------- |
| id list (0x00)                               | stringList          | Returns a list of ids of all induction loops within the scenario (the given Induction Loop ID is ignored)        | [getIDList](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getIDList)                               |
| position (0x42)                              | double              | Returns the position of the induction loop at its lane, counted from the lane's begin, in meters.               | [getPosition](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getPosition)                           |
| lane ID (0x51)                               | string              | Returns the ID of the lane the induction loop is placed at.                                                      | [getLaneID](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLaneID)                               |
| count (0x01)                                 | int                 | Returns the number of induction loops within the scenario (the given Induction Loop ID is ignored)               | [getIDCount](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getIDCount)                             |
| last step vehicle number (0x10)              | int                 | Returns the number of vehicles that were on the named induction loop within the last simulation step \[\#\];<br><br>**Note:**This value corresponds to the *nVehEntered* measure of [induction loops](../Simulation/Output/Induction_Loops_Detectors_(E1).md).     | [getLastStepVehicleNumber](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastStepVehicleNumber) |
| last step mean speed (0x11)                  | double              | Returns the mean speed of vehicles that were on the named induction loop within the last simulation step \[m/s\] | [getLastStepMeanSpeed](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastStepMeanSpeed)         |
| last step vehicle ids (0x12)                 | stringList          | Returns the list of ids of vehicles that were on the named induction loop in the last simulation step            | [getLastStepVehicleIDs](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastStepVehicleIDs)       |
| last step occupancy (0x13)                   | double              | Returns the percentage of time the detector was occupied by a vehicle \[%\]                                      | [getLastStepOccupancy](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastStepOccupancy)         |
| last step mean vehicle length (0x15)         | double              | The mean length of vehicles which were on the detector in the last step \[m\]                                    | [getLastStepMeanLength](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastStepMeanLength)       |
| last step's time since last detection (0x16) | double              | The time since last detection \[s\]                                                                              | [getTimeSinceDetection](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getTimeSinceDetection)       |
| last step's vehicle data (0x17)              | complex (see below) | A complex structure containing several information about vehicles which passed the detector                      | [getVehicleData](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getVehicleData)                     |
| interval occupancy (0x23)  | double | The percentage of the time the detector was occupied by a vehicle during the current interval | [getIntervalOccupancy](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getIntervalOccupancy)  |
| interval speed (0x24)  | double | The average (time mean) speed of vehicles during the current interval | [getIntervalMeanSpeed](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getIntervalMeanSpeed)  |
| interval number (0x25)  |int | The number of vehicles (or persons, if so configured) that passed the detector during the current interval | [getIntervalVehicleNumber](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getIntervalVehicleNumber)  |
| interval ids (0x26)   | stringList | The ids of vehicles (or persons, if so configured) that passed the detector during the current interval | [getIntervalVehicleIDs](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getIntervalVehicleIDs)  |
| last interval occupancy (0x27)  | double | The percentage of the time the detector was occupied by a vehicle during the previous interval | [getLastIntervalOccupancy](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastIntervalOccupancy)  |
| last interval speed (0x28)  | double | The average (time mean) speed of vehicles during the previous interval | [getLastIntervalMeanSpeed](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastIntervalMeanSpeed)  |
| last interval number (0x29)  |int | The number of vehicles (or persons, if so configured) that passed the detector during the previous interval | [getLastIntervalVehicleNumber](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastIntervalVehicleNumber)  |
| last interval ids (0x2a)   | stringList | The ids of vehicles (or persons, if so configured) that passed the detector during the previous interval | [getLastIntervalVehicleIDs](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastIntervalVehicleIDs)  |

## Response 0xb0: Induction Loop Variable

|  ubyte   |      string       |            ubyte            |  <return_type\>   |
| :------: | :---------------: | :-------------------------: | :--------------: |
| Variable | Induction Loop ID | Return type of the variable | <VARIABLE_VALUE\> |

The respond to a **"Command Get Induction Loop Variable"**.

### Response to "last step's vehicle data" (0x17)

The return type is "complex", the following fields are:

| ubyte |              int              | <INFORMATION_PACKET\> | ... | <INFORMATION_PACKET\> |
| :---: | :---------------------------: | :------------------: | :-: | :------------------: |
| "int" | number of information packets | <INFORMATION_PACKET\> | ... | <INFORMATION_PACKET\> |

Where each information packet looks like:

|  ubyte   |   string   |  ubyte   |     double     |  ubyte   |      double      |  ubyte   |      double      |  ubyte   |     string      |
| :------: | :--------: | :------: | :------------: | :------: | :--------------: | :------: | :--------------: | :------: | :-------------: |
| "string" | Vehicle ID | "double" | Vehicle Length | "double" | Entry Time \[s\] | "double" | Leave Time \[s\] | "string" | Vehicle Type ID |

## Notes

- You can find [some further description on induction
  loops](../Simulation/Output/Induction_Loops_Detectors_(E1).md)

## Completed passages

| Variable | ValueType | Description | Python method |
| --- | --- | --- | --- |
| interval passed vehicle number (0x2b) | int | The number of completed passages during the current interval | [getIntervalPassedVehicleNumber](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getIntervalPassedVehicleNumber) |
| interval passed vehicle IDs (0x2c) | stringList | One ID per completed passage during the current interval | [getIntervalPassedVehicleIDs](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getIntervalPassedVehicleIDs) |
| last interval passed vehicle number (0x2d) | int | The number of completed passages during the previous interval | [getLastIntervalPassedVehicleNumber](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastIntervalPassedVehicleNumber) |
| last interval passed vehicle IDs (0x2e) | stringList | One ID per completed passage during the previous interval | [getLastIntervalPassedVehicleIDs](https://sumo.dlr.de/pydoc/traci/_inductionloop.html#InductionLoopDomain.getLastIntervalPassedVehicleIDs) |

The completed-passage variables apply to microscopic detectors. They use the
same records as `nVehContrib` in the detector output. A passage belongs to
the interval in which the vehicle or person clears the detector. Vehicles that
leave the detector early do not contribute a passage.
