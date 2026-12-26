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
# @date    2026-12-26

import os
import sys

from PIL import Image

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def laneWidths(image):
    """return the widths of the dark lanes in the center column, relative to their distance"""
    x = image.width // 2
    runs = []
    previous = False
    for y in range(image.height):
        dark = max(image.getpixel((x, y))) < 64
        if dark:
            if previous:
                runs[-1][1] = y
            else:
                runs.append([y, y])
        previous = dark
    if len(runs) != 2:
        return "found %s lanes" % len(runs)
    distance = (sum(runs[1]) - sum(runs[0])) / 2.
    # rounding to quarters hides rasterization differences
    return " ".join(["%.2f" % (round(4 * (end - begin + 1) / distance) / 4.) for begin, end in runs])


view = traci.gui.DEFAULT_VIEW
traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml",
             "-a", "input_additional.add.xml", "-g", "settings.xml", "--window-size", "600,600",
             "--delay", "0", "--no-step-log"])
try:
    traci.simulationStep(10)
    # lane 1o_0 (empty) above lane 1fi_0 (with a halting vehicle outside of the view)
    traci.gui.setBoundary(view, 220, 480, 260, 520)
    for scheme in ("occupancy", "speed", "unknownID", "unknownAttribute"):
        traci.gui.setSchema(view, scheme)
        traci.gui.screenshot(view, "out.png", 512, 512)
        traci.simulationStep()
        with Image.open("out.png") as image:
            print(scheme, "1o_0 1fi_0:", laneWidths(image.convert("RGB")))
finally:
    traci.close()
