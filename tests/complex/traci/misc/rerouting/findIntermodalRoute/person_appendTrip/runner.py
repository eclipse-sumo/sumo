#!/usr/bin/env python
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
# @date    2026-12-25


from __future__ import print_function
from __future__ import absolute_import
import os
import sys
sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa


def printPlan(personID):
    print("%s (%s remaining stages)" % (personID, traci.person.getRemainingStages(personID)))
    for i in range(traci.person.getRemainingStages(personID)):
        s = traci.person.getStage(personID, i)
        print("  type=%s line='%s' destStop='%s' arrivalPos=%.2f edges=%s" % (
            s.type, s.line, s.destStop, s.arrivalPos, " ".join(s.edges)))


def expectError(*args, **kwargs):
    try:
        traci.person.appendTrip(*args, **kwargs)
    except traci.TraCIException as e:
        print("Error:", e)


traci.start([sumolib.checkBinary('sumo'),
             "-n", "input_net.net.xml",
             "-a", "input_additional.add.xml,input_additional2.add.xml",
             "-r", "input_routes.rou.xml",
             "--tripinfo-output", "tripinfo.xml",
             "--device.tripinfo.probability", "0",
             "--no-step-log"])
traci.simulationStep()

# append a public transport trip to a walk
traci.person.add("public", "A0B0", 10)
traci.person.appendWalkingStage("public", ["A0B0"], 100)
traci.person.appendTrip("public", "B0B1", "public")
printPlan("public")

# the person has no stages yet
traci.person.add("walk", "A0B0", 10)
traci.person.appendTrip("walk", "B1A1", arrivalPos=-20, walkFactor=0.5)
printPlan("walk")

# two trips with a personal car and one with a personal bicycle before the first one starts
traci.person.add("car", "A0B0", 10)
traci.person.appendTrip("car", "B1A1", "car", arrivalPos=50)
traci.person.appendTrip("car", "A0B0", vTypes="fastCar")
traci.person.appendTrip("car", "B0B1", "bicycle")
printPlan("car")

traci.person.add("error", "A0B0", 10)
traci.person.appendWaitingStage("error", 1)
expectError("error", "unknown")
expectError("error", "B1A1", "plane")
expectError("error", "B1A1", vTypes="unknown")
expectError("error", "B1A1", arrivalPos=10000)
expectError("error", "railWE")
printPlan("error")

appendedWhileRiding = False
while traci.person.getIDCount() > 0 and traci.simulation.getTime() < 3000:
    traci.simulationStep()
    if not appendedWhileRiding and "public" in traci.person.getIDList() and traci.person.getVehicle("public"):
        print("riding", traci.person.getVehicle("public"))
        traci.person.appendTrip("public", "A1B1")
        printPlan("public")
        appendedWhileRiding = True
print("persons left:", traci.person.getIDList())
traci.close()
