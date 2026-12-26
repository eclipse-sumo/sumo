---
title: Change Rerouter State
---

# Command 0x48: Change Rerouter State

| ubyte | string | ubyte | value |
| :---: | :---: | :---: | :---: |
| Variable | Rerouter ID | Value type | New value |

## Set parameter (0x7e)

Call `traci.rerouter.setParameter(rerouterID, key, value)`. In the protocol, the value is a compound containing two typed strings, the key and its new value.

| Key | Accepted values | Effect |
| --- | --- | --- |
| `probability` | A numeric string from `"0"` to `"1"`, inclusive, or an empty string. | A number overrides the configured probability. An empty string clears the override and restores the configured probability. |
| `routeProbReroute.<routeID>` | A non-negative finite numeric string. | Sets the probability weight of `<routeID>` in the active interval, adding the known route to the interval if absent. Setting `"0"` disables that route. |

Unsupported keys, unknown rerouter IDs, unknown route IDs, inactive intervals, and invalid values raise a TraCI error. Read current values with [`getParameter`](Rerouter_Value_Retrieval.md#parameter_retrieval_0x7e).

```python
traci.rerouter.setParameter("R1", "probability", "0.75")
traci.rerouter.setParameter("R1", "probability", "")
traci.rerouter.setParameter("R1", "routeProbReroute.route1", "0")
traci.rerouter.setParameter("R1", "routeProbReroute.route2", "1")
```
