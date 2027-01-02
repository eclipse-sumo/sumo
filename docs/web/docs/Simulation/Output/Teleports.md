---
title: Teleport Output
---

Use **--teleport-output** {{DT_FILE}} to record [vehicle teleports](../Why_Vehicles_are_teleporting.md) as they start. The output includes vehicles removed by **--time-to-teleport.remove**. Each record gives the origin of the teleport, including the lane in microscopic simulation or the zero-based segment index in mesoscopic simulation.

```xml
<teleports>
    <teleport time="25.00" id="vehicle" edge="edge" lane="edge_0" reason="jam" removed="0"/>
</teleports>
```

| Attribute | Description |
|-----------|-------------|
| `time` | Simulation time of the teleport, in seconds by default. |
| `id` | Vehicle ID. |
| `edge` | Edge where the teleport began. |
| `lane` | Origin lane in microscopic simulation. |
| `segment` | Origin segment index within the edge in mesoscopic simulation. |
| `reason` | One of `bidi`, `blocked`, `collision`, `disconnected`, `highway`, `jam`, `laneEnd`, `railSignal`, `wrongLane`, and `yield`. Mesoscopic simulation reports `disconnected` or `jam`. |
| `removed` | Whether **--time-to-teleport.remove** removed the vehicle at its origin. |
