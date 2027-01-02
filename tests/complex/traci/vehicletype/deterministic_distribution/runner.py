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
# @author  Mark Colley
# @date    2026-12-25

# types of a deterministic vTypeDistribution which are assigned via TraCI
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary('sumo'), "-n", "input_net2.net.xml", "-a", "input_additional.add.xml",
             "-r", "input_routes.rou.xml", "--no-step-log", "--device.rerouting.threads", "2"] + sys.argv[1:])

# queries of the distribution do not advance its sequence
print("length of dist", [traci.vehicletype.getLength("dist") for _ in range(3)])
for i in range(4):
    traci.vehicle.add("added%s" % i, "r", typeID="dist")
    traci.vehicletype.getLength("dist")
    traci.person.add("person%s" % i, "WC", 10, typeID="personDist")
    traci.person.appendWalkingStage("person%s" % i, ["WC"], 50)
for i in range(4):
    print("added%s" % i, traci.vehicle.getTypeID("added%s" % i))
for i in range(4):
    print("person%s" % i, traci.person.getTypeID("person%s" % i))

for i in range(4):
    traci.vehicle.setType("added%s" % i, "dist")
    print("setType added%s" % i, traci.vehicle.getTypeID("added%s" % i))
    traci.person.setType("person%s" % i, "personDist")
    print("setType person%s" % i, traci.person.getTypeID("person%s" % i))

for _ in range(4):
    traci.simulationStep()
for flow in ("trip", "defaultTrip"):
    print(flow, " ".join([traci.vehicle.getTypeID("%s.%s_0" % (flow, i)) for i in range(10)]))
# a type that cannot depart with the given speed does not block the sequence
for i in range(4):
    try:
        traci.vehicle.add("mixed%s" % i, "r", typeID="mixedDist", departSpeed="5")
        print("mixed%s" % i, traci.vehicle.getTypeID("mixed%s" % i))
    except traci.TraCIException as e:
        print(e)
# neither does a type that is not allowed on any edge when adding vehicles without a route
for lane in traci.lane.getIDList():
    traci.lane.setDisallowed(lane, ["rail"])
for i in range(4):
    try:
        traci.vehicle.add("noRoute%s" % i, "", typeID="railDist")
        print("noRoute%s" % i, traci.vehicle.getTypeID("noRoute%s" % i))
    except traci.TraCIException as e:
        print(e)
traci.close()
