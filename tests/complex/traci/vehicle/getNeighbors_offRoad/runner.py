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
# @date    2026-12-06

from __future__ import print_function
import os
import sys
import warnings

warnings.simplefilter('ignore', ResourceWarning)

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa
import traci.constants as tc  # noqa

traci.start([
    sumolib.checkBinary("sumo"),
    "-n", "input_net2.net.xml",
    "-r", "input_routes.rou.xml",
    "--no-step-log",
] + sys.argv[1:])

traci.simulationStep()
print("onRoad getNeighbors:", traci.vehicle.getNeighbors("parked", 2))

for _ in range(10):
    if traci.vehicle.isStoppedParking("parked") and "jumping" in traci.vehicle.getTeleportingIDList():
        break
    traci.simulationStep()

print("parked:", traci.vehicle.isStoppedParking("parked"))
print("parked getNeighbors:", traci.vehicle.getNeighbors("parked", 2))
print("teleporting:", "jumping" in traci.vehicle.getTeleportingIDList())
print("teleporting getNeighbors:", traci.vehicle.getNeighbors("jumping", 2))

traci.vehicle.add("remoteOffRoad", "r0", depart="30")
traci.vehicle.moveToXY("remoteOffRoad", "", -1, 500.0, 500.0, keepRoute=2)
print("remoteOffRoad visible:", "remoteOffRoad" in traci.vehicle.getIDList())

try:
    print("pending getNeighbors:", traci.vehicle.getNeighbors("pending", 2))
    print("remoteOffRoad getNeighbors:", traci.vehicle.getNeighbors("remoteOffRoad", 2))
    traci.vehicle.subscribe("pending", [tc.VAR_NEIGHBORS], parameters={tc.VAR_NEIGHBORS: ("B", 2)})
    traci.simulationStep()
    neighbors = traci.vehicle.getSubscriptionResults("pending")[tc.VAR_NEIGHBORS]
    if isinstance(neighbors, tuple):
        empty = neighbors == ()
    else:
        # The bindings expose this compound subscription as a TraCIResult.
        empty = neighbors.getString() == "[]"
    print("pending subscription empty:", empty)
    traci.close()
except traci.FatalTraCIError as err:
    print("FatalTraCIError:", err)
