#!/usr/bin/env python
# -*- coding: utf-8 -*-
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
# @author  Jakob Erdmann
# @date    2026-12-06

from __future__ import print_function
from __future__ import absolute_import
import os
import sys
import warnings

warnings.simplefilter("ignore", ResourceWarning)

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

sumoBinary = sumolib.checkBinary("sumo")
cmd = [
    sumoBinary,
    "-n", "input_net2.net.xml",
    "-r", "input_routes.rou.xml",
    "--lanechange.duration", "3.0",
    "--step-length", "0.1",
    "--default.action-step-length", "0.1",
    "--collision.check-junctions",
    "--collision.action", "none",
    "--no-step-log",
    "-S", "-Q",
]
traci.start(cmd + sys.argv[1:])
try:
    traci.route.add("r0", ["SC", "CN"])
    traci.vehicletype.copy("DEFAULT_VEHTYPE", "long")
    traci.vehicletype.setLength("long", 20.0)

    # 1. Take over vehicle during continuous lane change onto rightmost lane and release (#8381)
    traci.vehicle.add("v0", "r0", departLane="1", departPos="10", departSpeed="10")
    traci.vehicle.setSpeedMode("v0", 0)
    traci.vehicle.setSpeed("v0", 10.0)
    traci.simulationStep()
    traci.vehicle.changeLane("v0", 0, 5.0)
    for _ in range(5):
        traci.simulationStep()
    x0, y0 = traci.vehicle.getPosition("v0")
    print("case1_before", traci.vehicle.getLaneID("v0"), round(traci.vehicle.getLateralLanePosition("v0"), 2))
    for step in range(5):
        traci.vehicle.moveToXY("v0", "", -1, 104.95, y0 + 1.0 * (step + 1), 0.0, keepRoute=2)
        traci.vehicle.setSpeed("v0", 10.0)
        traci.simulationStep()
    traci.vehicle.setSpeedMode("v0", 31)
    traci.vehicle.setSpeed("v0", -1)
    for _ in range(25):
        traci.simulationStep()
    print("case1_after", traci.vehicle.getLaneID("v0"), round(traci.vehicle.getLateralLanePosition("v0"), 2),
          traci.vehicle.getSignals("v0"))
    traci.vehicle.remove("v0")

    # 2. Take over long vehicle on same lane (keepLane) with partial occupation during continuous lane change
    traci.vehicle.add("v1", "r0", typeID="long", departLane="1", departPos="85", departSpeed="10")
    traci.vehicle.add("v2", "r0", departLane="0", departPos="65", departSpeed="12")
    while traci.vehicle.getLaneID("v1") != "CN_1":
        traci.simulationStep()
    traci.vehicle.changeLane("v1", 0, 5.0)
    traci.simulationStep()
    x1, y1 = traci.vehicle.getPosition("v1")
    traci.vehicle.moveToXY("v1", "CN", 1, 101.65, y1 + 1.0, 0.0, keepRoute=1)
    traci.simulationStep()
    traci.vehicle.changeLane("v2", 1, 5.0)
    for _ in range(25):
        traci.simulationStep()
    print("case2_after", traci.vehicle.getLaneID("v1"), round(traci.vehicle.getLateralLanePosition("v1"), 2),
          traci.vehicle.getLaneID("v2"))
    traci.vehicle.remove("v1")
    traci.vehicle.remove("v2")

    # 3. Move vehicle outside road network during continuous lane change without leaving ghost shadow occupation
    traci.vehicle.add("v3", "r0", departLane="1", departPos="40", departSpeed="10")
    traci.vehicle.add("v4", "r0", departLane="1", departPos="15", departSpeed="13")
    traci.simulationStep()
    traci.vehicle.changeLane("v3", 0, 5.0)
    for _ in range(10):
        traci.simulationStep()
    for s in range(25):
        traci.vehicle.moveToXY("v3", "", -1, 130.0, 45.0 + s * 0.5, 0.0, keepRoute=2)
        if s == 1:
            traci.vehicle.changeLane("v4", 0, 5.0)
        traci.simulationStep()
    print("case3_after", traci.vehicle.getLaneID("v3"), traci.vehicle.getLaneID("v4"),
          round(traci.vehicle.getSpeed("v4"), 2))
    traci.vehicle.remove("v3")
    traci.vehicle.remove("v4")

    # 4. Vehicle.moveTo onto rightmost lane during continuous lane change
    traci.vehicle.add("v5", "r0", departLane="1", departPos="10", departSpeed="10")
    traci.simulationStep()
    traci.vehicle.changeLane("v5", 0, 5.0)
    for _ in range(5):
        traci.simulationStep()
    traci.vehicle.moveTo("v5", "SC_0", 25.0)
    for _ in range(25):
        traci.simulationStep()
    print("case4_after", traci.vehicle.getLaneID("v5"), round(traci.vehicle.getLateralLanePosition("v5"), 2))

    traci.close()
except traci.FatalTraCIError as e:
    print(e, file=sys.stderr)
