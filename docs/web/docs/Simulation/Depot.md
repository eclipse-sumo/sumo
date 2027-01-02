---
title: Depot
---

# Depot

A depot counts the vehicles of a given type that are stored on a set of edges.
Vehicles of this type can only depart from these edges if the depot holds at least
one vehicle, and they can only arrive there if the depot has a free place.
Depots are defined in an [additional file](../sumo.md#format_of_additional_files):

```xml
<additional>
    <depot id="d0" edges="E0 E1" type="bus" initialCount="5" maxCount="10" file="depot.xml"/>
</additional>
```

| Attribute        | Value Type                      | Default   | Description                                                              |
| ---------------- | ------------------------------- | --------- | ------------------------------------------------------------------------ |
| **id**           | id (string)                     |           | The id of the depot                                                      |
| **edges**        | list of edge ids                |           | The edges on which departures and arrivals are counted                   |
| **type**         | id of a vType or a distribution |           | The vehicles to which the depot applies                                  |
| **initialCount** | int (non-negative)              | 0         | The number of stored vehicles at the start                               |
| **maxCount**     | int (non-negative)              | unlimited | The number of stored vehicles at which the depot is full                 |
| **file**         | file name                       |           | The [output file](#output) for departures and arrivals                   |
| **shape**        | list of positions               |           | A polygon with this shape shows the depot in [sumo-gui](../sumo-gui.md)  |

The attributes `color`, `fill`, `layer`, `lineWidth` and `name` have the same meaning as for [polygons](Shapes.md).
The current count is available as the parameter `count` of the polygon.

# Behavior

- Each departure on a depot edge decreases the count by 1. While the count is 0, vehicles wait for insertion.
- Each arrival on a depot edge increases the count by 1. While the count has reached *maxCount*, vehicles wait at their
  arrival position. They are not teleported because of this waiting time.
- In the microscopic model, a vehicle reserves a place as soon as it could no longer stop at its arrival position.
- If the attribute *arrivalEdge* of a vehicle selects a depot edge before the end of the route, the vehicle arrives at
  this edge. With [mesosim](Meso.md) it arrives at the end of this edge instead of the start of the next one.
- A vehicle is also counted if it is teleported beyond its arrival edge. A teleport because of a collision can therefore
  increase the count above *maxCount*.
- If two depots share an edge for the same vehicle type, both apply and a warning is written.
- The count is part of the [simulation state](SaveAndLoad.md).

# Output

```xml
<depot-output>
    <event time="28.00" id="d0" edge="E1" vehicle="v0" type="bus" action="arrive" count="6"/>
    <event time="40.00" id="d0" edge="E0" vehicle="v1" type="bus" action="depart" count="5"/>
</depot-output>
```
