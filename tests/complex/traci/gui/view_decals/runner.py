#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-02


import os
from pathlib import Path
import sys
import time
import xml.etree.ElementTree as ET

import numpy as np
from matplotlib.image import imread, imsave

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

RED = (237, 5, 19)
BLUE = (12, 50, 244)
VIEW = traci.gui.DEFAULT_VIEW


def count_colors(name):
    image = Path(name + ".png").absolute()
    # Leave time for the GUI's Windows redraw throttle and pending changes.
    time.sleep(0.05)
    traci.gui.screenshot(VIEW, str(image), 256, 256)
    traci.simulationStep()
    for _ in range(100):
        try:
            pixels = np.rint(imread(image)[:, :, :3] * 255)
            break
        except (OSError, ValueError):
            time.sleep(0.05)
    else:
        raise RuntimeError("Could not read snapshot " + image.name)
    print(name)
    return tuple(np.count_nonzero(np.all(pixels == color, axis=2)) for color in (RED, BLUE))


for filename, color in [("red.png", RED), ("blue.png", BLUE)]:
    pixels = np.full((8, 8, 3), color, dtype=np.uint8)
    imsave(filename, pixels)

location = ET.parse("input_net.net.xml").getroot().find("location")
xmin, ymin, xmax, ymax = map(float, location.get("convBoundary").split(","))
x = xmin + (xmax - xmin) / 4
y = ymin + (ymax - ymin) / 4
Path("views.xml").write_text(
    '<viewsettings><decals><decal id="start" file="red.png" centerX="%s" centerY="%s" '
    'width="100" height="100" layer="-10"/></decals></viewsettings>\n' % (x, y),
    encoding="utf-8",
)

traci.start([sumolib.checkBinary("sumo-gui"), "-n", "input_net.net.xml", "-g", "views.xml",
             "--start", "--quit-on-end", "--end", "100", "--no-step-log",
             "--duration-log.disable", "--window-size", "450,350"], numRetries=3)
try:
    traci.simulationStep()
    traci.gui.setBoundary(VIEW, x - 110, y - 110, x + 110, y + 110)

    red, blue = count_colors("initial")
    assert red > 500 and blue == 0, (red, blue)

    traci.gui.setDecal(VIEW, "other", "blue.png", x, y, 100, 100, -5)
    red, blue = count_colors("added")
    assert blue > 500 and red < blue * 0.05, (red, blue)

    traci.gui.setDecalLayer(VIEW, "start", -1)
    red, blue = count_colors("relayered")
    assert red > 500 and blue < red * 0.05, (red, blue)

    traci.gui.setDecal(VIEW, "start", "blue.png", x, y, 70, 70, 0)
    red, blue = count_colors("replaced")
    assert blue > 500 and red == 0, (red, blue)

    traci.gui.removeDecal(VIEW, "start")
    traci.gui.removeDecal(VIEW, "other")
    assert count_colors("removed") == (0, 0)

    for request in [
        lambda: traci.gui.removeDecal(VIEW, ""),
        lambda: traci.gui.setDecalLayer(VIEW, "missing", float("nan")),
        lambda: traci.gui.setDecal(VIEW, "invalid", "red.png", x, y, 0, 100),
        lambda: traci.gui.setDecal(VIEW, "invalid", ".", x, y, 100, 100),
        lambda: traci.gui.setDecal(VIEW, "invalid", "missing.png", x, y, 100, 100),
    ]:
        try:
            request()
        except traci.TraCIException:
            continue
        raise RuntimeError("Accepted invalid decal input")
    print("invalid inputs rejected")
finally:
    traci.close()
