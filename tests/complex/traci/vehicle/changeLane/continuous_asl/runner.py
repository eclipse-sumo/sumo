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
             "--lanechange.duration", "1",
             ] + sys.argv[1:])

# only lane 1 of the first edge continues to the second edge
traci.route.add("r0", ["3si", "4o"])
# depart in consecutive steps, so that only v2 receives the command in an action step
for i, lane in enumerate("0001"):
    vehID = "v%s" % i
    traci.vehicle.add(vehID, "r0", departLane=lane, departPos=str(200 - 15 * i), departSpeed="max", arrivalPos="10")
    traci.vehicle.setLaneChangeMode(vehID, 0)
    traci.simulationStep()
traci.simulationStep(1.2)
# from now on v0, v1 and v2 may change to lane 1 but v3 may not leave it
for laneID in ("3si_0", "3si_2"):
    traci.lane.setDisallowed(laneID, ["passenger"])
for vehID in traci.vehicle.getIDList():
    traci.vehicle.changeLane(vehID, 1 - traci.vehicle.getLaneIndex(vehID), 100)

previous = None
while traci.simulation.getTime() < 10:
    traci.simulationStep()
    vehicles = ["%s:%s" % (lane, vehID) for lane in ("3si_0", "3si_1", "4o_0")
                for vehID in traci.lane.getLastStepVehicleIDs(lane)]
    if vehicles != previous:
        print(" ".join([str(traci.simulation.getTime())] + vehicles))
        previous = vehicles

traci.close()
