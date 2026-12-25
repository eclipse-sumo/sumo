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
# @author  Mark Colley
# @date    2026-12-25

# moveToXY holds a vehicle across two lanes and then moves it back to its lane center.
# A follower on the second lane must stop behind it and drive on afterwards (#7496).

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

for options in (["--lanechange.duration", "3"], ["--lateral-resolution", "0.8"]):
    print(" ".join(options))
    sys.stdout.flush()
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml",
                 "--no-step-log", "--no-duration-log"] + options + sys.argv[1:])
    traci.route.add("north", ["SC", "CN"])
    traci.vehicle.add("blocker", "north", departLane="0", departPos="60", departSpeed="0")
    traci.vehicle.add("follower", "north", departLane="1", departPos="5", departSpeed="0")
    traci.vehicle.setLaneChangeMode("follower", 0)
    traci.simulationStep()
    x, y = traci.vehicle.getPosition("blocker")
    for step in range(18):
        # the left side of the blocker overlaps the second lane until step 13
        offset = 1.55 if step < 13 else 0
        traci.vehicle.moveToXY("blocker", "SC", 0, x - offset, y, angle=0, keepRoute=2)
        traci.simulationStep()
        print("step=%s shadowLane=%s follower: lane=%s pos=%.2f speed=%.2f" % (
            step, traci.vehicle.getShadowLaneID("blocker"), traci.vehicle.getLaneID("follower"),
            traci.vehicle.getLanePosition("follower"), traci.vehicle.getSpeed("follower")))
    traci.close()
    sys.stdout.flush()

# moveToXY ends a running continuous lane change, and the offset towards the road edge needs no shadow lane
print("lane change")
sys.stdout.flush()
traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml",
             "--no-step-log", "--no-duration-log", "--lanechange.duration", "4"] + sys.argv[1:])
traci.route.add("north", ["SC", "CN"])
traci.vehicle.add("changer", "north", departLane="0", departPos="10", departSpeed="5")
traci.vehicle.setSpeed("changer", 5)
traci.simulationStep()
traci.vehicle.changeLane("changer", 1, 100)
traci.simulationStep()
traci.simulationStep()
x, y = traci.vehicle.getPosition("changer")
traci.vehicle.moveToXY("changer", "SC", 1, traci.lane.getShape("SC_1")[0][0] - 1.55, y + 5, angle=0, keepRoute=2)
for step in range(3):
    traci.simulationStep()
    print("step=%s lane=%s posLat=%.2f shadowLane=%s" % (
        step, traci.vehicle.getLaneID("changer"), traci.vehicle.getLateralLanePosition("changer"),
        traci.vehicle.getShadowLaneID("changer")))
traci.close()
