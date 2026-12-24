#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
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
# @date    2026-12-13

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml",
             "-r", "input_routes.rou.xml", "--no-step-log", "--duration-log.disable"] + sys.argv[1:])
traci.simulationStep()

for vehID in ("default", "current", "explicit", "first"):
    print(vehID, traci.vehicle.getArrivalLane(vehID))

lane = traci.vehicle.getArrivalLane("random")
print("random lane valid", 0 <= lane < 3)
print("random lane stable", all(traci.vehicle.getArrivalLane("random") == lane for _ in range(8)))

for vehID in ("default", "current", "explicit"):
    print(vehID, "arrival speed", traci.vehicle.getArrivalSpeed(vehID))

traci.vehicle.setArrivalSpeed("explicit", 0)
print("updated arrival speed", traci.vehicle.getArrivalSpeed("explicit"))
for speed in (-0.5, float("nan")):
    try:
        traci.vehicle.setArrivalSpeed("explicit", speed)
    except traci.TraCIException:
        pass
    else:
        raise AssertionError("Invalid arrival speed was accepted: %s" % speed)
print("arrival speed after rejected values", traci.vehicle.getArrivalSpeed("explicit"))
traci.vehicle.setArrivalSpeed("explicit", -1)
print("current arrival speed", traci.vehicle.getArrivalSpeed("explicit"))

traci.vehicle.setArrivalLane("explicit", 1)
print("updated arrival lane", traci.vehicle.getArrivalLane("explicit"))
for laneIndex in (-2, 3):
    try:
        traci.vehicle.setArrivalLane("explicit", laneIndex)
    except traci.TraCIException:
        pass
    else:
        raise AssertionError("Invalid arrival lane was accepted: %s" % laneIndex)
print("arrival lane after rejected values", traci.vehicle.getArrivalLane("explicit"))
traci.vehicle.setArrivalLane("explicit", -1)
print("current arrival lane", traci.vehicle.getArrivalLane("explicit"))

traci.vehicle.setArrivalPos("random", 120)
print("updated arrival position", traci.vehicle.getArrivalPos("random"))
traci.vehicle.setArrivalPos("random", -20)
position = traci.vehicle.getArrivalPos("random")
laneLength = traci.lane.getLength("4si_0")
print("negative arrival offset", abs(position - (laneLength - 20)) < 1e-6)
for invalid in (-laneLength - 1, laneLength + 1, float("nan")):
    try:
        traci.vehicle.setArrivalPos("random", invalid)
    except traci.TraCIException:
        pass
    else:
        raise AssertionError("Invalid arrival position was accepted: %s" % invalid)
print("arrival position after rejected values", traci.vehicle.getArrivalPos("random") == position)
print("arrival lane unchanged by position update", traci.vehicle.getArrivalLane("random") == lane)

traci.simulationStep(8)
assert "early_edge" in traci.vehicle.getIDList()
traci.vehicle.setArrivalLane("early_edge", 2)
print("lane on arrival edge before route end", traci.vehicle.getArrivalLane("early_edge"))
traci.vehicle.setArrivalPos("early_edge", 100)
print("position on arrival edge before route end", traci.vehicle.getArrivalPos("early_edge"))

traci.close()
