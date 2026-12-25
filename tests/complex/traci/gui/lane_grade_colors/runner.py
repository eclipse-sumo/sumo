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
# @date    2026-12-25

import os
import sys

from PIL import Image

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

# a slope of 10 percent has the color of the threshold 0.1 (yellow), steeper slopes than 30 percent are red
colors = {"yellow": (255, 255, 0), "red": (255, 0, 0)}
view = traci.gui.DEFAULT_VIEW
traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml", "-g", "settings.xml",
             "--window-size", "600,600", "--delay", "0", "--no-step-log"])
try:
    traci.simulationStep()
    traci.gui.setBoundary(view, 40, -5, 60, 5)
    for scheme in ("edge", "segment"):
        traci.gui.setSchema(view, scheme)
        traci.gui.screenshot(view, "out.png", 512, 512)
        traci.simulationStep()
        with Image.open("out.png") as image:
            found = {color for count, color in image.convert("RGB").getcolors(image.width * image.height)}
            print(scheme, *(name for name, color in colors.items() if color in found))
finally:
    traci.close()
