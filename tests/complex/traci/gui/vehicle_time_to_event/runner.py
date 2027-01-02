#!/usr/bin/env python
# -*- coding: utf-8 -*-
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


# vehicle colors defined in settings.xml for the values < -20, [-20, 0) and >= 0
colors = [("below-20", (19, 73, 151)), ("negative", (173, 41, 83)), ("positive", (31, 141, 61))]

# in meso the vehicle drives at step 55 and waits at a red light since step 83
for model, options in [("micro", []), ("meso", ["--mesosim", "--meso-junction-control"])]:
    traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml",
                 "-r", "input_routes.rou.xml", "-g", "settings.xml",
                 "--window-size", "600,600", "--delay", "0", "--no-step-log"] + options)
    try:
        for step in (55, 95, 125):
            filename = "%s-%s.png" % (model, step)
            traci.simulationStep(step)
            waiting = traci.vehicle.getWaitingTime("traveller") > 0
            # meso draws a waiting vehicle at the end of its segment which may differ from its position
            center = traci.junction.getPosition("0") if waiting else traci.vehicle.getPosition("traveller")
            traci.gui.setZoom(traci.gui.DEFAULT_VIEW, 500)
            traci.gui.setOffset(traci.gui.DEFAULT_VIEW, *center)
            traci.gui.screenshot(traci.gui.DEFAULT_VIEW, filename, 512, 512)
            traci.simulationStep()
            with Image.open(filename) as image:
                found = [color for count, color in image.convert("RGB").getcolors(image.width * image.height)]
            print(model, step, waiting,
                  [name for name, color in colors if color in found])
    finally:
        traci.close()
