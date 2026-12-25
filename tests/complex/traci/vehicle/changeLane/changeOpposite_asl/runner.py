#!/usr/bin/env python
# -*- coding: utf-8 -*-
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

traci.start([sumolib.checkBinary('sumo'),
             "-n", "input_net.net.xml",
             "--no-step-log",
             "--step-length", "0.1",
             "--default.action-step-length", "0.3",
             "--default.speeddev", "0",
             ] + sys.argv[1:])

traci.route.add("r0", ["a"])
for vehID, pos in (("v0", 30), ("v1", 5)):
    traci.vehicle.add(vehID, "r0", departPos=pos, departSpeed="max")
    traci.vehicle.setLaneChangeMode(vehID, 0)

# time: (vehicle, direction). Only the first command arrives in an action step.
# The following action steps are at 2.0 for v0 and at 3.1 and 4.1 for v1
commands = {
    1.3: ("v0", 1),
    1.8: ("v0", -1),
    2.9: ("v1", 1),
    3.9: ("v1", -1),
}
previous = None
while traci.simulation.getTime() < 5:
    time = traci.simulation.getTime()
    if time in commands:
        vehID, direction = commands[time]
        print(time, "command", vehID, direction)
        # the request lasts until the next action step
        traci.vehicle.changeLaneRelative(vehID, direction, 0.2)
    traci.simulationStep()
    vehicles = ["%s:%s" % (lane, vehID) for lane in ("a_0", "-a_1", "-a_0")
                for vehID in traci.lane.getLastStepVehicleIDs(lane)]
    if vehicles != previous:
        print(" ".join([str(traci.simulation.getTime())] + vehicles))
        previous = vehicles

traci.close()
