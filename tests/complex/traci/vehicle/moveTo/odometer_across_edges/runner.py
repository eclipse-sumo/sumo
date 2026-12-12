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
# @date    2026-12-04

import os
import sys

if os.environ.get("SUMO_HOME"):
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

if "--mesosim" in sys.argv:
    print("moveTo requires microscopic simulation")
    sys.exit(0)

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "--no-step-log"] + sys.argv[1:])
try:
    traci.route.add("r", ["SC", "CN", "NC", "CS"])
    traci.vehicle.add("ego", "r", departPos="89", departLane="0")
    traci.simulationStep()

    for lane, position in (("SC_0", 90), (":C_11_0", 1), ("CN_0", 1), (":C_11_0", 1),
                           ("SC_0", 90), ("CN_0", 1), ("SC_0", 90), ("CS_0", 5), ("SC_0", 90)):
        traci.vehicle.moveTo("ego", lane, position)
        print(lane, position, "distance", round(traci.vehicle.getDistance("ego"), 2))

    # A vehicle waiting for insertion can already have a tentative lane.
    traci.vehicle.add("blocker", "r", departPos="30", departLane="0")
    traci.vehicle.add("pending", "r", depart="2", departPos="30", departLane="0")
    traci.simulationStep()
    traci.vehicle.setSpeed("blocker", 0)
    traci.simulationStep()
    assert "pending" in traci.simulation.getPendingVehicles()
    traci.vehicle.moveTo("pending", "CN_0", 10)
    print("forced departure distance", traci.vehicle.getDistance("pending"))
finally:
    traci.close()
