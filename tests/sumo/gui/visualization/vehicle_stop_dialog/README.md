# Vehicle stop dialog geometry

Run this interactive fixture from its directory in a dedicated GUI test session.

```sh
sumo-gui -c sumo.sumocfg -g settings.xml --start
```

1. Right-click the stopped vehicle (`probe`) near the center of the view and select **Show Stops**.
2. Record the dialog position and size. Move and resize the dialog, then close it.
3. Open **Show Stops** again for the same vehicle. Compare the reopened position and size with `dialog-geometry.txt`.
