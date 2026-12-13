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

traci.close()
