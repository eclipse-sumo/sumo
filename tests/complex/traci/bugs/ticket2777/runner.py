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
# @author  Michael Behrisch
# @author  Jakob Erdmann
# @author  Daniel Krajzewicz
# @date    2011-03-04


from __future__ import print_function
from __future__ import absolute_import
import os
import sys
if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import traci  # noqa
import sumolib  # noqa


def check(vehID, steps=1, separator=True):
    for i in range(steps):
        if i > 0:
            traci.simulationStep()
        if vehID in traci.vehicle.getIDList():
            print("%s vehicle %s on lane=%s pos=%s speed=%s" % (
                traci.simulation.getTime(),
                vehID,
                traci.vehicle.getLaneID(vehID),
                traci.vehicle.getLanePosition(vehID),
                traci.vehicle.getSpeed(vehID)))
    if steps > 1 and separator:
        print()


vehID = "v0"
traci.start([sumolib.checkBinary("sumo"), '-c', 'sumo.sumocfg'] + sys.argv[1:])
traci.simulationStep()
check(vehID)
try:
    print("%s setStop for %s" % (traci.simulation.getTime(), vehID))
    traci.vehicle.setStop(vehID, "beg", pos=1.0, laneIndex=0, duration=5)
except traci.TraCIException:
    pass
check(vehID, 10)

traci.simulationStep(21)
vehID = "v1"
check(vehID)
try:
    print("%s setStop for %s" % (traci.simulation.getTime(), vehID))
    traci.vehicle.setStop(vehID, "end", pos=1.0, laneIndex=0, duration=5)
except traci.TraCIException:
    pass
check(vehID, 10)

traci.simulationStep(41)
vehID = "v2"
check(vehID)
try:
    print("%s setStop for %s" % (traci.simulation.getTime(), vehID))
    traci.vehicle.setStop(vehID, "middle", pos=1.0, laneIndex=0, duration=5)
except traci.TraCIException:
    pass
check(vehID, 10)

traci.simulationStep(61)
vehID = "v3"
check(vehID)
try:
    print("%s setStop for %s" % (traci.simulation.getTime(), vehID))
    traci.vehicle.setStop(vehID, "middle", pos=1.0, laneIndex=0, duration=5)
except traci.TraCIException:
    pass
check(vehID, 10)

traci.simulationStep(81)
vehID = "v4"
check(vehID)
print("%s setStop for %s" % (traci.simulation.getTime(), vehID))
traci.vehicle.setStop(vehID, "end", pos=25.0, laneIndex=0, duration=5)
check(vehID, 10, separator=False)

traci.close()


if "--mesosim" not in sys.argv[1:]:
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net3.net.xml",
                 "--no-step-log", "--default.speeddev", "0"] + sys.argv[1:])
    traci.trafficlight.setRedYellowGreenState("C", "G" * len(traci.trafficlight.getRedYellowGreenState("C")))
    traci.route.add("turn", ["SC", "CE"])
    vehID = "v"
    traci.vehicle.add(vehID, "turn", departLane="3", departPos="30", departSpeed="max")
    traci.simulationStep()
    # The connector from SC_3 to CE_3 is longer than the parallel connector from SC_2.
    traci.vehicle.moveTo(vehID, "SC_3", traci.lane.getLength("SC_3") - 0.2)
    traci.vehicle.setStop(vehID, "CE", pos=1, duration=4, laneIndex=3)
    traci.simulationStep(8)
    print("Stop after longer connector reached:", traci.vehicle.isStopped(vehID))
    traci.close()
