---
title: Friendly Positioning
---

The `friendlyPos` attribute lets SUMO adjust an out-of-range position when it loads a stopping place or detector. Their position attributes use meters along the lane. SUMO converts a negative value by adding the lane length. On a 100 m lane, `-12` becomes `88`.

The default is `friendlyPos="false"`. An invalid position then produces an error. The element always needs a lane ID that exists in the network.

## Stopping places

[Bus and train stops](Public_Transport.md#bus_stops), container stops, [parking areas](ParkingArea.md), and [charging stations](../Models/Electric.md#charging_stations) use `startPos` and `endPos` to define an interval. With `friendlyPos="true"`, SUMO first adjusts `endPos` to fit between 0.1 m and the lane length. Then it adjusts `startPos` to be at least 0 m and at least 0.1 m before the corrected end. The lane must be at least 0.1 m long. An interval can become shorter after the correction.

## Detectors

With `friendlyPos="true"`, SUMO clips an out-of-range `pos` to the nearest lane endpoint for a point [E1 loop](Output/Induction_Loops_Detectors_(E1).md), an [instantaneous E1 loop](Output/Instantaneous_Induction_Loops_Detectors.md), or an [E3 entry or exit](Output/Multi-Entry-Exit_Detectors_(E3).md). On a 100 m lane, `pos="115"` becomes 100 m and `pos="-115"` becomes 0 m. For E3, set `friendlyPos` separately on each `<detEntry>` or `<detExit>` that needs correction.

An E1 loop can also have a positive `length`. With friendly positioning enabled, SUMO limits that length to the lane length. It then moves the zone upstream if needed to keep its end within the lane. See the [E2 documentation](Output/Lanearea_Detectors_(E2).md) for lane-area detector definitions.

## Example

Suppose `beg_0` is 100 m long. The bus stop below occupies meters 95 to 100 and the detector lies at meter 100. Save the definitions in an additional file and load it with `--additional-files`.

```xml
<additional>
    <busStop id="exampleStop" lane="beg_0" startPos="95" endPos="115" friendlyPos="true"/>
    <inductionLoop id="exampleLoop" lane="beg_0" pos="115" file="detector.xml" friendlyPos="true"/>
</additional>
```
