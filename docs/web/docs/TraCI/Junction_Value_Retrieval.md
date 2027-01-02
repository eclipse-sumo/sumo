---
title: Junction Value Retrieval
---

## Command 0xa9: Get Junction Variable

|  ubyte   |   string    |
| :------: | :---------: |
| Variable | Junction ID |

Asks for the value of a certain variable of the named junction.

The following variable values can be retrieved, the type of the return
value is also shown in the table.

<center>
**Overview Retrievable Junction Variables**
</center>

| Variable        | ValueType  | Description                                                        | [Python Method](../TraCI/Interfacing_TraCI_from_Python.md)        |
| --------------- | ---------- | --------------------------------------------------------------------------------------------- | ----------------------------------- |
| id list (0x00)  | stringList | Returns a list of ids of all junctions within the scenario (the given Junction ID is ignored) | [getIDList](https://sumo.dlr.de/pydoc/traci/_junction.html#JunctionDomain.getIDList)     |
| count (0x01)    | int        | Returns the number of junctions within the scenario (the given Junction ID is ignored)        | [getIDCount](https://sumo.dlr.de/pydoc/traci/_junction.html#JunctionDomain.getIDCount)   |
| position (0x42) | position   | Returns the position of the named junction \[m,m\]                                            | [getPosition](https://sumo.dlr.de/pydoc/traci/_junction.html#JunctionDomain.getPosition) |
| shape (0x4e)    | 2D-polygon | Returns the shape (list of 2D-positions) of the named junction                                | [getShape](https://sumo.dlr.de/pydoc/traci/_junction.html#JunctionDomain.getShape)  |
| incoming edges (0x7b)    | stringList | Returns the ids of all incoming edges                               | [getIncomingEdges](https://sumo.dlr.de/pydoc/traci/_junction.html#JunctionDomain.getIncomingEdges)  |
| incoming edges (0x7c)    | stringList | Returns the ids of all outgoing edges                               | [getOutgoingEdges](https://sumo.dlr.de/pydoc/traci/_junction.html#JunctionDomain.getOutgoinggEdges)  |
| approaching vehicles (0x3f) | compound | Returns the vehicles which are approaching a connection; the given ID is the incoming lane (see below) | [getApproaching](https://sumo.dlr.de/pydoc/traci/_junction.html#JunctionDomain.getApproaching) |

### Response 0xb9: Junction Variable

|  ubyte   |   string    |            ubyte            |  <return_type\>   |
| :------: | :---------: | :-------------------------: | :---------------: |
| Variable | Junction ID | Return type of the variable | <VARIABLE_VALUE\> |

The respond to a **"Command Get Junction Variable"**.

## Approaching vehicles (0x3f)

The object ID of this command is the ID of the incoming lane of the connection. The ID of the target lane follows as a typed string (ubyte 0x0c, string). The value contains one item per vehicle which is registered as approaching the connection. Pedestrians are not listed.

The value is a compound which holds the number of vehicles (typed int) followed by five typed values for each vehicle: vehicle ID (string), willPass (ubyte), distance (double), arrivalTime (double) and leavingTime (double).

- willPass: whether the vehicle requests to pass the connection
- distance: distance from the vehicle front to the connection in m
- arrivalTime: estimated simulation time in s at which the vehicle front arrives at the connection
- leavingTime: estimated simulation time in s at which the vehicle leaves the connection

The values are the ones which the vehicle registered when it last planned its movement. This happens before the vehicle moves, so the distance refers to the position at the beginning of the last action step. For the same reason a vehicle is still listed directly after the step in which it entered the connection. In the microscopic model, the list is empty after loading a simulation state until the next simulation step. Connections at rail signals and rail crossings and connections that start on an internal lane are exempt because the state file contains their approaching vehicles.

In the [mesoscopic model](../Simulation/Meso.md), vehicles are only registered at connections with junction control. Junction control is enabled by the option **--meso-junction-control**, by the attribute `junctionControl` of the [meso edge type](../Simulation/Meso.md#configuration_by_edge_type), or for an edge that enters a roundabout. Usually only the first vehicle of each queue is registered. The distance always has the value INVALID_DOUBLE_VALUE.
