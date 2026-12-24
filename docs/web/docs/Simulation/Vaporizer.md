---
title: Vaporizer
---

# Vaporizer

Vaporizers are deprecated. A vaporizer removes vehicles entering an edge while it is active. Define it in an additional file:

```xml
<additional>
    <vaporizer id="<EDGE_ID>" begin="<START_TIME>" end="<END_TIME>"/>
</additional>
```

## Migrating to a rerouter

Use a [destination rerouter](Rerouter.md#special-destination-values) with `terminateRoute` to end trips on the selected edge during an interval.

```xml
<additional>
    <rerouter id="removeVehicles" edges="removeHere">
        <interval begin="20" end="60">
            <destProbReroute id="terminateRoute" probability="1"/>
        </interval>
    </rerouter>
</additional>
```

A vaporizer discards vehicles scheduled to depart from the edge while it is active. It marks vehicles removed in transit with `vaporized="vaporizer"` in the [tripinfo output](Output/TripInfo.md). The rerouter counts affected vehicles as arrivals, including those departing from the edge. In a microscopic simulation, the rerouter can also end trips for vehicles already on the edge when the interval begins.
