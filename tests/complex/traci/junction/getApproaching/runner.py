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

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import traci.constants as tc  # noqa
import sumolib  # noqa


def printApproaching(approaching):
    for vehID, willPass, distance, arrivalTime, leavingTime in approaching:
        print("  %s willPass=%s distance=%.2f arrivalTime=%.2f leavingTime=%.2f" %
              (vehID, willPass, distance, arrivalTime, leavingTime))


traci.start([sumolib.checkBinary('sumo'), "-n", "input_net.net.xml", "--no-step-log"] + sys.argv[1:])
traci.route.add("approach", ["E0", "E1"])
traci.route.add("exit", ["E1"])
# the stopped vehicle blocks the exit of the priority junction J1 so the others may not pass at first
traci.vehicle.add("blocker", "exit", departPos="6")
traci.vehicle.setStop("blocker", "E1", pos=6, duration=12)
traci.vehicle.add("first", "approach", departPos="60")
traci.vehicle.add("second", "approach", departPos="40")
printApproaching(traci.junction.getApproaching("E0_0", "E1_0"))
traci.junction.subscribe("E0_0", [tc.VAR_APPROACHING], parameters={tc.VAR_APPROACHING: "E1_0"})
for step in range(20):
    traci.simulationStep()
    print("step", traci.simulation.getTime())
    for vehID in ("first", "second"):
        if vehID in traci.vehicle.getIDList():
            print(" %s road=%s pos=%.2f" %
                  (vehID, traci.vehicle.getRoadID(vehID), traci.vehicle.getLanePosition(vehID)))
    approaching = traci.junction.getApproaching("E0_0", "E1_0")
    print(" approaching")
    printApproaching(approaching)
    subscribed = traci.junction.getSubscriptionResults("E0_0")[tc.VAR_APPROACHING]
    assert subscribed == approaching, subscribed
for link in [("unknown", "E1_0"), ("E0_0", "unknown"), ("E0_0", "-E0_0")]:
    try:
        traci.junction.getApproaching(*link)
    except traci.TraCIException as e:
        print(e)
traci.close()
