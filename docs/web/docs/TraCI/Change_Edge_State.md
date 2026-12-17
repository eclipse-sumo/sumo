---
title: Change Edge State
---

# Command 0xca: Change Edge State

|  ubyte   | string  |       ubyte       | <value_type\> |
| :------: | :-----: | :---------------: | :----------: |
| Variable | Edge ID | Type of the value |  New Value   |

Changes the state of an edge. Because it is possible to change different
values of a edge, the number of parameter to supply and their types
differ between commands. The following values can be changed, the
parameter which must be given are also shown in the table.


<center>**Overview Changeable Edge Variables**</center>

| Variable                                     | ValueType              | Description  | [Python Method](../TraCI/Interfacing_TraCI_from_Python.md)   |
| -------------------------------------------- | ------------------------------------------------- | -------------------------- | ------------------------------------ |
| change global travel time information (0x58) | compound (begin time, end time, value), see below | Inserts the information about the travel time of the named edge valid from begin time to end time into the global edge weights times container. | [adaptTraveltime](https://sumo.dlr.de/pydoc/traci/_edge.html#EdgeDomain.adaptTraveltime) |
| change global effort information (0x59)      | compound (begin time, end time, value), see below | Inserts the information about the effort of the named edge valid from begin time to end time into the global edge weights container.            | [setEffort](https://sumo.dlr.de/pydoc/traci/_edge.html#EdgeDomain.setEffort)             |
| change max speed (0x41)                      |                                                   | Set a new maximum speed (in m/s) for all lanes of the edge.                                                                                     | [setMaxSpeed](https://sumo.dlr.de/pydoc/traci/_edge.html#EdgeDomain.setMaxSpeed)         |


The message contents are as following:

### Vehicle class permissions (0x34 and 0x35)

Use `setAllowed` (0x34) or `setDisallowed` (0x35) to set vehicle class permissions on every lane of an edge. Each command accepts a string list. To mark a change as temporary, pass `transient=True`. The client then sends a compound containing the string list and an unsigned byte with value 1. Routing mode 8 ignores the temporary change. Passing an empty list to `setDisallowed` with the flag removes the TraCI restriction.

### change edge travel time information (0x58)

|         byte          |              int              |        byte         |      double       |        byte         |     double      |        byte         |          double          |
| :-------------------: | :----------------: | :-----------------: | :---------------: | :-----------------: | :-------------: | :-----------------: | :----------------------: |
| value type *compound* | number of elements (always=3) | value type *double* | begin time (in s) | value type *double* | end time (in s) | value type *double* | travel time value (in s) |

Setting the travel time value to `INVALID_DOUBLE_VALUE` (2^30) removes all stored travel time
information for the edge. When a whole-range travel time is set (begin 0, end 2^30), previously
stored values for the edge are replaced.

### change edge effort information (0x59)

|         byte          |              int              |        byte         |      double       |        byte         |     double   |        byte      |     double          |
| :-------------------: | :------------------: | :-----------------: | :---------------: | :-----------------: | :-------------: | :-----------------: | :-------------: |
| value type *compound* | number of elements (always=3) | value type *double* | begin time (in s) | value type *double* | end time (in s) | value type *double* | effort value (abstract) |
