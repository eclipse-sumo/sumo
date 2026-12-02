---
title: FCDReplay
---

The FCD replay device uses [floating car data (FCD)](Output/FCDOutput.md) to replay recorded vehicle and person trajectories in a microscopic simulation.

# Record and replay

Record trajectories as XML. Keep the default network coordinates and FCD attributes for replay.

```sh
sumo -n network.net.xml -r demand.rou.xml --step-length 0.1 --fcd-output recorded.xml
```

Replay the recording on the same network. SUMO creates the recorded vehicles and persons from the FCD file. Use the same step length as the recording when you want to retain every sample.

```sh
sumo -n network.net.xml --step-length 0.1 --device.fcd-replay.files recorded.xml --fcd-output replayed.xml
```

Use `sumo-gui` to view the replay, or compare `replayed.xml` with `recorded.xml` at the recorded times.

# Replay input

- Use FCD XML with timestamped `<timestep>` elements that contain `<vehicle>` or `<person>` elements. The standard FCD output includes positions in the network's Cartesian coordinate system. If you recorded with **--fcd-output.geo** or **--fcd-output.utm**, convert the positions to network coordinates before replaying them.
- Keep the vehicle `lane` and person `edge` attributes when you have them. If a vehicle's initial sample omits its lane, SUMO uses its coordinates to find a nearby lane.
- Load any custom vehicle or person types referenced in the recording, for example with **--additional-files**. Give other demand loaded in the replay distinct IDs to avoid duplicate vehicle or person definitions.

# Timing

SUMO reads samples at the times recorded in the file. With a coarser simulation step, the vehicle replay device applies the latest sample due at the current step. A vehicle created from the recording is removed after SUMO has applied its final sample and reached the end of its input file.

# Options

| Option | Description |
| --- | --- |
| **--device.fcd-replay.files** | Read one or more FCD XML files. Separate multiple paths with commas. **--device.fcd-replay.file** is an alias. |
| **--device.fcd-replay.consistency** | Select which attributes to use. The default, `all`, uses all supported fields. To select individual fields, give a comma-separated list from `x`, `y`, `edge`, `lane`, `speed`, `position` (the XML attribute `pos`), `angle`, and `type`. Include both `x` and `y` to replay Cartesian positions. |
