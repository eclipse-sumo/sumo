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
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-late

# @file    runner.py
# @author  Michael Behrisch
# @date    2026-04-06

from __future__ import absolute_import
from __future__ import print_function
import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


sumoBinary = sumolib.checkBinary("sumo-gui")
testHome = os.environ.get("TEXTTEST_HOME", os.path.join(os.path.dirname(__file__), "..", "..", ".."))
netFile = os.path.join(testHome, "sumo", "net.net.xml")
imgFile = os.path.join(testHome, "sumo", "gui", "visualization", "poi_image", "dlr.gif")

traci.start([
    sumoBinary, "--no-step-log", "--no-duration-log", "-S", "-Q",
    "--gui-testing-debug-gl", "--message-log", "stdout", "--error-log", "stderr",
    "-n", netFile, "-r", "input_routes.rou.xml",
], port=sumolib.miscutils.getFreeSocketPort())

traci.simulationStep()
traci.poi.add("poi0", 10.0, 10.0, (255, 0, 0, 255), "test")
traci.poi.setPosition("poi0", 20.0, 20.0)
traci.poi.setWidth("poi0", 4.0)
traci.poi.setHeight("poi0", 4.0)
traci.poi.setImageFile("poi0", imgFile)
traci.poi.highlight("poi0", (0, 255, 0, 255), 5.0, 200, 2.0, 0)

traci.polygon.add("poly_veh", [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)], (0, 0, 255, 255), True)
traci.polygon.setShape("poly_veh", [(0.0, 0.0), (3.0, 0.0), (3.0, 3.0), (0.0, 3.0)])
traci.polygon.addDynamics("poly_veh", "v0")

traci.polygon.add("poly_ped", [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)], (255, 255, 0, 255), True)
traci.polygon.addDynamics("poly_ped", "p0")

for _ in range(5):
    traci.simulationStep()

traci.poi.remove("poi0")
traci.polygon.remove("poly_ped")
traci.simulationStep()
traci.close()
