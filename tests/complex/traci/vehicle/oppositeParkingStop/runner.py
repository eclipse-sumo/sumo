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
# @date    2026-12-26

from __future__ import print_function
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary('sumo'),
             "-n", "input_net.net.xml",
             "-a", "input_additional.add.xml",
             "-r", "input_routes.rou.xml",
             "--no-step-log",
             ] + sys.argv[1:])


def step(until):
    while traci.simulation.getTime() < until:
        traci.simulationStep()
        for vehID in traci.simulation.getArrivedIDList():
            print("time", traci.simulation.getTime(), "arrived", vehID)


def printStops(vehID):
    stops = traci.vehicle.getStops(vehID)
    print(vehID, [(s.stoppingPlaceID, s.lane, s.duration) for s in stops])


try:
    # parkingArea on the opposite side: add the stop, then change its duration
    step(1)
    traci.vehicle.setParkingAreaStop("update", "pa_0", duration=10)
    traci.vehicle.setParkingAreaStop("update", "pa_0", duration=20)
    printStops("update")
    # replace the stop, first on the same parkingArea, then in forward direction
    step(51)
    traci.vehicle.setParkingAreaStop("replace", "pa_0", duration=10)
    traci.vehicle.replaceStop("replace", 0, "pa_0", duration=15, flags=traci.constants.STOP_PARKING_AREA)
    printStops("replace")
    traci.vehicle.replaceStop("replace", 0, "pa_1", duration=5, flags=traci.constants.STOP_PARKING_AREA)
    printStops("replace")
    # cancel the stop
    step(101)
    traci.vehicle.setParkingAreaStop("cancel", "pa_0", duration=10)
    traci.vehicle.setParkingAreaStop("cancel", "pa_0", duration=0)
    printStops("cancel")
    # reject a stop behind the vehicle
    step(165)
    print("late at", round(traci.vehicle.getLanePosition("late"), 2))
    try:
        traci.vehicle.setParkingAreaStop("late", "pa_0", duration=10)
    except traci.TraCIException as e:
        print("rejected:", e)
    printStops("late")
    step(200)
except traci.TraCIException as e:
    print("Error:", e)
traci.close()
