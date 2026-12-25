# Plots of static value lists

The parameter dialog offers a plot for a generic parameter whose key starts with `plot_` and whose value is a list `x1,y1 x2,y2 ...`. The test tools cannot operate this dialog, so run this fixture by hand from its directory.

```sh
sumo-gui -c sumo.sumocfg -g settings.xml
```

1. Right-click the red POI near the center of the view and select **Show Parameter**.
2. `param:plot_flow` and `param:plot_speed` show the plot symbol. `param:plot_bad` (malformed) and `param:flow` (no prefix) show the static symbol.
3. Click the plot symbol of `param:plot_flow`. The plot shows the points (0, 1) and (60, 3).
4. Check **Multiplot** and click the plot symbol of `param:plot_speed`. Both lists share the x axis from 0 to 90.
5. Repeat steps 1 to 3 with the induction loop `loop` to the left of the POI, once without and once with the option `--mesosim`. `param:plot_flow` shows the plot symbol and can be plotted in both cases.
