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
# @date    2026-12-03

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "-r", "input_routes.rou.xml",
             "--no-step-log", "--default.departlane", "1", "--default.departspeed", "5"])
try:
    traci.vehicle.add("omitted", "route", depart="1")
    traci.vehicle.addFull("optional", "route", depart="2", speedFactor=1.0)
    traci.vehicle.add("explicit", "route", depart="3", departLane="first", departSpeed="0")
    traci.vehicle.add("lane_only", "route", depart="4", departLane="first")
    traci.vehicle.add("speed_only", "route", depart="5", departSpeed="0")
    traci.vehicle.addLegacy("legacy", "route", depart=6)

    for vehicle in ("xml", "omitted", "optional", "explicit", "lane_only", "speed_only", "legacy"):
        traci.simulationStep()
        print(vehicle, traci.vehicle.getLaneID(vehicle), "%.1f" % traci.vehicle.getSpeed(vehicle))
        traci.vehicle.remove(vehicle)
finally:
    traci.close()
