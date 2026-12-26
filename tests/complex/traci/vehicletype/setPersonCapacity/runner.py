#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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

"""setting the person capacity of a type, a vehicle and a person"""

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa
import traci.constants as tc  # noqa


def report(step):
    print("%s: time=%s edge=%s capacity=%s persons=%s" % (
        step, traci.simulation.getTime(), traci.vehicle.getRoadID("bus"),
        traci.vehicle.getPersonCapacity("bus"), traci.vehicle.getPersonIDList("bus")))


def runUntil(condition):
    while not condition() and traci.simulation.getTime() < 500:
        traci.simulationStep()


traci.start([sumolib.checkBinary("sumo"), "-c", "sumo.sumocfg"] + sys.argv[1:])
traci.vehicletype.copy("DEFAULT_VEHTYPE", "bus")
traci.vehicletype.setPersonCapacity("bus", 1)
print("type capacity", traci.vehicletype.getPersonCapacity("bus"))

traci.vehicle.add("bus", "horizontal", typeID="bus")
traci.vehicle.setStop("bus", "2si", pos=200, duration=20)
traci.vehicle.setStop("bus", "3si", pos=200, duration=20, flags=tc.STOP_TRIGGERED)
for person in ("p0", "p1"):
    traci.person.add(person, "2si", pos=195)
    traci.person.appendDrivingStage(person, "4si", "ANY")
runUntil(lambda: traci.vehicle.getRoadID("bus") == "1o")
report("left the first stop")
print("waiting p1:", traci.person.getRoadID("p1"), repr(traci.person.getVehicle("p1")))

# persons on board stay when the capacity drops below their number
traci.vehicle.setPersonCapacity("bus", 0)
report("capacity lowered")
print("type capacity", traci.vehicletype.getPersonCapacity("bus"))
runUntil(lambda: traci.vehicle.getRoadID("bus") == "4o")
report("left the triggered stop")

traci.person.setPersonCapacity("p1", 7)
print("person capacity", traci.person.getPersonCapacity("p1"),
      "of default type", traci.vehicletype.getPersonCapacity("DEFAULT_PEDTYPE"))

for domain, objID in ((traci.vehicletype, "bus"), (traci.vehicle, "bus"), (traci.person, "p1")):
    try:
        domain.setPersonCapacity(objID, -1)
    except traci.TraCIException as e:
        print("error:", e)
    print("capacity", domain.getPersonCapacity(objID))
traci.close()
