# Routes of a person plan

This is an interactive fixture for the person context menu. Run it from its directory.

```sh
sumo-gui -c sumo.sumocfg -g settings.xml --start
```

The plan of person `p0` is a walk, a stop with `actType="shopping"`, a ride with line 42 and another walk. The simulation halts at time 20. The bus flow has not inserted a vehicle at that time.

Right-click the person on the left side of the network and select **Show All Routes**. Expected:

- the edges of both walks are highlighted
- the bus stop on the lower left is highlighted and labelled with `stop duration:60.00 actType:shopping`
- the edges of the bus route between the two bus stops are highlighted

Select **Hide All Routes** to remove the highlighting. **Show Current Route** highlights the edges of the first walk only.
