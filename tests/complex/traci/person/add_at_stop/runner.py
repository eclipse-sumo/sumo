#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2020-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

options = ["-n", "input_net2.net.xml", "--save-state.transportables",
           "-a", "input_additional.add.xml", "--no-step-log"] + sys.argv[1:]
traci.start([sumolib.checkBinary("sumo")] + options)
try:
    traci.person.add("fromStop", stopID="station")
    traci.person.add("fromPosition", "CN", 12, stopID="station")
    traci.person.add("fromEdge", "CN", 15)
    traci.person.add("later", depart=30, stopID="station")
    traci.person.appendDrivingStage("later", "CS", "laterBus")
    for person in ("fromStop", "fromPosition", "fromEdge"):
        stage = traci.person.getStage(person)
        print(person, stage.destStop, stage.edges, stage.arrivalPos)
        traci.person.appendDrivingStage(person, "CS", "bus")
    traci.simulationStep()
    print("waiting at station", sorted(traci.busstop.getPersonIDs("station")))
    traci.simulation.saveState("riders.xml")
    traci.simulation.loadState("riders.xml")
    print("reloaded in place", sorted(traci.busstop.getPersonIDs("station")))
    traci.load(options + ["--load-state", "riders.xml"])
    print("restored", sorted(traci.busstop.getPersonIDs("station")), traci.person.getStage("later").destStop,
          traci.person.getStage("fromPosition", -1).arrivalPos)
    traci.route.add("service", ["CN", "NC", "CS"])
    traci.vehicle.add("bus", "service")
    traci.vehicle.setLine("bus", "bus")
    traci.vehicle.setBusStop("bus", "station", duration=5)
    for _ in range(20):
        traci.simulationStep()
        passengers = traci.vehicle.getPersonIDList("bus")
        if {"fromStop", "fromPosition"}.issubset(passengers):
            break
    print("boarded from station", sorted(set(passengers).intersection(["fromStop", "fromPosition"])))
    print("waiting after boarding", sorted(traci.busstop.getPersonIDs("station")))
    traci.simulationStep(31)
    print("after scheduled departure", sorted(traci.busstop.getPersonIDs("station")))
    for edge, pos, stop in [("", 0, "missing"), ("NC", 15, "station"), ("CN", 21, "station")]:
        try:
            traci.person.add("retry", edge, pos, stopID=stop)
        except traci.TraCIException as exc:
            print(exc)
    traci.person.add("retry", stopID="station")
finally:
    traci.close()
