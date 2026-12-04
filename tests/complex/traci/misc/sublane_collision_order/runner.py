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

import os
import sys

if "--mesosim" in sys.argv:
    sys.exit(0)

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


lane = "1fi_0"
traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
             "--lateral-resolution", "0.8", "--collision.action", "warn", "--collision.mingap-factor", "1",
             "--no-step-log", "--no-duration-log", "--step-length", "0.2", "--seed", "42"] + sys.argv[1:])
try:
    traci.simulationStep()
    for _ in range(25):
        vehicles = traci.lane.getLastStepVehicleIDs(lane)
        if len(vehicles) == 10:
            break
        traci.simulationStep()
    assert len(vehicles) == 10, (vehicles, traci.simulation.getPendingVehicles(), traci.vehicle.getIDList())
    for vehicle in traci.vehicle.getIDList():
        traci.vehicle.setSpeedMode(vehicle, 0)
        traci.vehicle.setSpeed(vehicle, 0)
    traci.vehicle.moveTo("v6", lane, 100)
    traci.vehicle.moveTo("v5", lane, 110)
    traci.vehicle.moveTo("v4", lane, 118)
    traci.simulationStep()
    collisions = {(entry.collider, entry.victim) for entry in traci.simulation.getCollisions()}
    assert ("v6", "v4") in collisions, collisions
    print("Detected a long leader within the follower's minimum gap.")

    traci.vehicle.moveTo("v4", lane, 132)
    traci.vehicle.moveTo("v5", lane, 100)
    traci.vehicle.moveTo("v6", lane, 100)
    traci.simulationStep()
    assert traci.vehicle.getLanePosition("v5") == traci.vehicle.getLanePosition("v6")
    collisions = {(entry.collider, entry.victim) for entry in traci.simulation.getCollisions()}
    assert {("v5", "v6"), ("v6", "v5")} <= collisions, collisions
    print("Detected both vehicles at the same front position.")
finally:
    traci.close()
