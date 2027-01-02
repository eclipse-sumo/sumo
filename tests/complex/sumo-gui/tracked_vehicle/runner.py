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

# A tracked vehicle must stay at the same place of the window while the
# simulation runs concurrently with the drawing (low delay).

from __future__ import absolute_import
from __future__ import print_function

import os
import sys
import threading
import time

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa
from PIL import ImageGrab  # noqa

# part of the sumo-gui window which shows the network (no toolbars)
VIEW = (0, 200, 750, 460)
positions = []
done = threading.Event()


def grabFrames():
    while not done.is_set():
        r, g, b = ImageGrab.grab(bbox=VIEW).convert("RGB").split()
        # bounding box of the pure red pixels (the vehicle)
        mask = r.point(lambda v: 255 if v == 255 else 0)
        for band in (g, b):
            mask.paste(0, mask=band.point(lambda v: 255 if v > 0 else 0))
        box = mask.getbbox()
        # frames from before the window shows the vehicle for the first time do not count
        if box is not None or positions:
            positions.append(None if box is None else (box[0], box[2]))


traci.start([sumolib.checkBinary("sumo-gui"), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
             "--step-length", "0.1", "--delay", "10", "--start", "--quit-on-end", "--no-step-log",
             "--window-size", "800,600", "--window-pos", "0,0"])
traci.simulationStep()
traci.gui.setZoom(traci.gui.DEFAULT_VIEW, 20000)
traci.gui.trackVehicle(traci.gui.DEFAULT_VIEW, "v")
for _ in range(10):
    traci.simulationStep()
# let the window catch up with the zoom
time.sleep(0.5)
grabber = threading.Thread(target=grabFrames)
grabber.start()
for _ in range(800):
    traci.simulationStep()
done.set()
grabber.join()
traci.close()
print("vehicle visible:", len(positions) > 0 and None not in positions)
# allow for rounding to neighboring pixels
left = [p[0] for p in positions if p is not None]
right = [p[1] for p in positions if p is not None]
print("vehicle keeps its place:", len(left) > 0 and max(left) - min(left) <= 1 and max(right) - min(right) <= 1)
