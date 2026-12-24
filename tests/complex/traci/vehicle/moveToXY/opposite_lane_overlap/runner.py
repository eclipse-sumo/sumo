#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2010-2026 German Aerospace Center (DLR) and others.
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
# @date    2026-12-18

import os
import sys

sys.path.append(os.path.join(os.environ.get("SUMO_HOME", "."), "tools"))

import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "--no-step-log", "--no-duration-log"]
            + sys.argv[1:])
try:
    traci.route.add("east", ["east"])
    traci.route.add("west", ["west"])
    y_east = traci.lane.getShape("east_0")[0][1]
    y_west = traci.lane.getShape("west_0")[0][1]
    cases = [
        ("east to west", 15, "east", "", y_west, 90, 2),
        ("west to east", 30, "west", "", y_east, 270, 2),
        ("overlapping east", 45, "east", "", 0.4, 90, 2),
        ("west hint", 60, "east", "west", y_west, 90, 2),
        ("off road", 75, "east", "", y_west + 20, 90, 2),
        ("fixed route", 90, "east", "", y_west, 90, 3),
    ]
    for name, x, route, _, _, _, _ in cases:
        pos = x if route == "east" else 100 - x
        traci.vehicle.add(name.replace(" ", "_"), route, departPos=str(pos), departSpeed="0")
    traci.simulationStep()
    for name, x, _, hint, y, angle, mode in cases:
        traci.vehicle.moveToXY(name.replace(" ", "_"), hint, 0, x, y, angle=angle, keepRoute=mode)
    traci.simulationStep()
    for name, _, _, _, _, _, _ in cases:
        veh_id = name.replace(" ", "_")
        x, y = traci.vehicle.getPosition(veh_id)
        print("%s: %s at %.1f, %.1f (%s)" % (
            name, traci.vehicle.getLaneID(veh_id) or "off-road", x, y, " ".join(traci.vehicle.getRoute(veh_id))))
finally:
    traci.close()
