#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys

from PIL import Image

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

view = traci.gui.DEFAULT_VIEW
vehicleColor = (255, 0, 255)
screenshots = ["step%s.png" % step for step in range(3)]
traci.start([sumolib.checkBinary("sumo-gui"), "-c", "sumo.sumocfg", "-S", "-Q", "--delay", "100"])
try:
    traci.simulationStep()
    traci.gui.setZoom(view, 2500)
    traci.vehicle.setColor("horiz", vehicleColor)
    traci.gui.trackVehicle(view, "horiz")
    traci.simulationStep(20)
    for filename in screenshots:
        traci.gui.screenshot(view, filename)
        traci.simulationStep()
finally:
    traci.close()

centered = []
for filename in screenshots:
    with Image.open(filename) as image:
        x, y = image.width // 2, image.height // 2
        center = image.crop((x - 5, y - 5, x + 6, y + 6)).convert("RGB")
        centered.append(any(color == vehicleColor for _, color in center.getcolors()))
print("Vehicle at the center of all screenshots:", all(centered))
