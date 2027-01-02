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

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib
import traci
import traci.constants as tc

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml",
             "-r", "input_routes.rou.xml", "-a", "input_additional.add.xml",
             "--no-step-log"] + sys.argv[1:])

vehicle = "ego"
traci.vehicle.setStop(vehicle, "offRoad", duration=5, flags=tc.STOP_PARKING_AREA)
traci.vehicle.setStop(vehicle, "SC", pos=65, duration=5)
traci.vehicle.setParkingAreaStop(vehicle, "onRoad", duration=5, flags=tc.STOP_DEFAULT)

for index, stop in enumerate(traci.vehicle.getStops(vehicle)):
    print(stop.stoppingPlaceID or stop.lane, "parking:", traci.vehicle.getStopParameter(vehicle, index, "parking"))

if "--mesosim" not in sys.argv:
    seen = set()
    for _ in range(100):
        traci.simulationStep()
        if vehicle in traci.vehicle.getIDList() and traci.vehicle.isStopped(vehicle):
            stop = traci.vehicle.getStops(vehicle)[0]
            label = stop.stoppingPlaceID or stop.lane
            if label not in seen:
                seen.add(label)
                print(label, "on lane:", vehicle in traci.lane.getLastStepVehicleIDs(stop.lane))
        if traci.simulation.getMinExpectedNumber() == 0:
            break

traci.close()
