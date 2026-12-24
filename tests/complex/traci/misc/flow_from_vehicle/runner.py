#!/usr/bin/env python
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

import sumolib  # noqa
import traci  # noqa

# the flow must not depend on data which is deleted together with the template vehicle or its flow
VEHICLES = ["modified", "typed", "dotted.id", "distributed", "short.0", "long.0"]

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
             "--no-step-log", "--no-duration-log"])
try:
    departPos = {}
    for step in range(300):
        traci.simulationStep()
        for vehID in traci.simulation.getDepartedIDList():
            departPos[vehID] = (traci.vehicle.getTypeID(vehID), traci.vehicle.getLanePosition(vehID))
            if vehID in VEHICLES:
                if vehID == "modified":
                    # creates a vehicle specific type
                    traci.vehicle.setMaxSpeed(vehID, 10)
                traci.vehicle.setFlowParameter(vehID, "period", 80)
                traci.vehicle.setFlowParameter(vehID, "end", 250)
    for vehID in VEHICLES:
        flow = sorted([v for v in departPos if v.startswith(vehID + ".")])
        print("flow '%s' inserted %s vehicles" % (vehID, len(flow)))
        if vehID in ("modified", "typed"):
            for typeID, pos in sorted(set([departPos[v] for v in flow])):
                print("  type '%s' departPos %.0f" % (typeID, pos))
    print("flow 'long' inserted %s vehicles" % len([v for v in departPos if v in ("long.0", "long.1")]))
finally:
    traci.close()
