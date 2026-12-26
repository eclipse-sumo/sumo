# Routes of a person plan

This is an interactive fixture for the person context menu. Run it from its directory.

```sh
sumo-gui -c sumo.sumocfg -g settings.xml --start
```

The plan of person `p0` is a walk, a stop with `actType="shopping"`, a ride with line 42 and another walk. The simulation halts at time 20. The bus flow has not inserted a vehicle at that time.

Right-click the person on the left side of the network and select **Show Current Route**. It highlights the edges of the first walk only. The menu has no entry for the rest of the plan.
