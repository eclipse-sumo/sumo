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

"""
ctrl+click on vehicles which are drawn with constant size in a zoomed out view
"""

from __future__ import absolute_import
from __future__ import print_function

import os
import sys
import time
import numpy as np
import pyautogui  # noqa

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def findColor(color):
    """return the bounding box of all screen pixels with the given color"""
    image = np.asarray(pyautogui.screenshot().convert("RGB")).astype(int)
    y, x = np.nonzero((np.abs(image - color) < 30).all(axis=2))
    return x.min(), x.max(), y.min(), y.max()


def clickSelects(vehID, x, y):
    pyautogui.keyDown("ctrl")
    pyautogui.click(int(x), int(y))
    pyautogui.keyUp("ctrl")
    time.sleep(0.5)
    traci.simulationStep()
    selected = traci.gui.isSelected(vehID)
    if selected:
        traci.gui.toggleSelection(vehID)
        traci.simulationStep()
    return selected


traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
             "-g", "settings.xml", "--window-size", "800,600", "--window-pos", "0,0"])
traci.simulationStep()
traci.gui.setBoundary(traci.gui.DEFAULT_VIEW, -500, -350, 500, 250)
traci.simulationStep()
time.sleep(1)  # give the gui a chance to draw itself
# the edge "short" is much shorter than the vehicle which is drawn on it, the edge "long" is longer
for vehID, color in (("short", (255, 0, 255)), ("long", (0, 255, 255))):
    xmin, xmax, ymin, ymax = findColor(color)
    y = (ymin + ymax) / 2
    for name, fraction in (("back", 0.1), ("middle", 0.5), ("front", 0.95)):
        print("click on %s of vehicle '%s' selects it: %s" %
              (name, vehID, clickSelects(vehID, xmin + fraction * (xmax - xmin), y)))
    print("click beside vehicle '%s' selects it: %s" % (vehID, clickSelects(vehID, (xmin + xmax) / 2, ymax + 15)))
traci.close()
