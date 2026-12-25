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
# @author  Josh
# @date    2026-12-14

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

traci.start([
    sumolib.checkBinary("sumo"),
    "-n", "input_net.net.xml",
    "-r", "input_routes.rou.xml",
    "--lateral-resolution", "0.8",
    "--no-step-log",
] + sys.argv[1:])

for _ in range(49):
    traci.simulationStep()
    t = traci.simulation.getTime()
    if t == 4:
        traci.vehicle.setLaneChangeMode("v_sub_left", 0)
        traci.vehicle.changeSublane("v_sub_left", 3.2)
    elif t == 14:
        traci.vehicle.setLaneChangeMode("v_sub_right", 0)
        traci.vehicle.changeSublane("v_sub_right", -3.2)
    elif t == 24:
        traci.vehicle.changeSublane("v_sub_default", -3.2)
    elif t == 34:
        traci.vehicle.changeLane("v_lane_left", 1, 10)
    elif t == 43:
        traci.vehicle.setLaneChangeMode("v_post_mid", 0)
        traci.vehicle.changeSublane("v_post_mid", 3.2)

    for vehID in traci.vehicle.getIDList():
        lane = traci.vehicle.getLaneID(vehID)
        pos = traci.vehicle.getLanePosition(vehID)
        if (lane.startswith("beg") and pos >= 180) or lane.startswith(":") or (lane.startswith("end") and pos <= 35):
            posLat = traci.vehicle.getLateralLanePosition(vehID)
            print("t=%.1f veh=%s lane=%s posLat=%.2f" % (t, vehID, lane, posLat))

traci.close()
