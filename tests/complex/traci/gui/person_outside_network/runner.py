#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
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

# persons moved outside the network must be drawn even if their edge is not visible

import os
import sys

from PIL import Image

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

RED = (255, 0, 0)
view = traci.gui.DEFAULT_VIEW


def check(label, x, y, radius=5):
    center = (0, 0)
    # the GUI thread overwrites the boundary if it searches the object below the mouse pointer at the same time
    while abs(center[0] - x) > 1 or abs(center[1] - y) > 1:
        traci.gui.setBoundary(view, x - radius, y - radius, x + radius, y + radius)
        traci.gui.screenshot(view, "out.png", 512, 512)
        traci.simulationStep()
        (xmin, ymin), (xmax, ymax) = traci.gui.getBoundary(view)
        center = ((xmin + xmax) / 2, (ymin + ymax) / 2)
    with Image.open("out.png") as image:
        colors = image.convert("RGB").getcolors(image.width * image.height)
    print(label, "visible:", RED in [color for _, color in colors])


def move(x, y):
    traci.person.moveToXY("p", "1fi", x, y, 90, keepRoute=6)
    traci.simulationStep()


traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml", "-g", "settings.xml",
             "--window-size", "600,600", "--delay", "0", "--no-step-log"])
traci.person.add("p", "1fi", 0)
traci.person.appendWalkingStage("p", ["1fi"], 200)
traci.person.setColor("p", RED + (255,))
traci.simulationStep()
check("on the edge", *traci.person.getPosition("p"))
move(700, 300)
check("outside the network", 700, 300)
for i in range(5):
    traci.simulationStep()
check("outside the network without remote control", 700, 300)
move(100, 498)
check("back on the edge", 100, 498)
move(300, 800)
check("outside the network again", 300, 800)
# the person is now smaller than the minimum size to show
check("outside the network zoomed out", 300, 800, 40)
traci.close()
