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
# @date    2026-12-24

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

# a person crosses the road in both directions, the vehicle on the far lane has to stop
for walk, vehicleRoute, startY, stepY in (
        (["WM", "MW"], ["EM", "MW"], -5, 0.1),
        (["MW", "WM"], ["WM", "ME"], 5, -0.1)):
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "--no-step-log",
                 "--step-length", "0.1"] + sys.argv[1:])
    traci.route.add("r", vehicleRoute)
    traci.vehicle.add("v", "r", departPos="40", departSpeed="10")
    p = "p0"
    traci.person.add(p, walk[0], pos=traci.lane.getLength(walk[0] + "_0") - 5)
    traci.person.appendWalkingStage(p, walk, arrivalPos=50)
    minSpeed = 10
    y = startY
    while abs(y - startY) < 10:
        traci.person.moveToXY(p, "", 0, y, keepRoute=2)
        traci.simulationStep()
        minSpeed = min(minSpeed, traci.vehicle.getSpeed("v"))
        y += stepY
    print("person walks %s, minimum vehicle speed %.1f" % ("north" if stepY > 0 else "south", minSpeed))
    sys.stdout.flush()
    traci.close()
