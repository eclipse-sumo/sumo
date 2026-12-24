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

import os
import sys
import xml.etree.ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "--begin", "5", "--step-length", "0.5",
             "--summary-output", "vehicle-summary.xml", "--duration-log.disable", "--no-step-log"] + sys.argv[1:])
summaries = {}
try:
    initial = traci.simulation.getSummary()
    assert repr(initial).startswith("SimulationSummary(time=5.0, loaded=0,")
    print("Initial time and running vehicles", initial.time, initial.running)
    traci.route.add("short", ["1o"])
    traci.vehicle.add("v", "short", depart="5")
    traci.simulation.subscribe([traci.constants.VAR_SIMULATION_SUMMARY])
    for step in range(500):
        traci.simulationStep()
        summary = traci.simulation.getSummary()
        subscribed = traci.simulation.getSubscriptionResults()[traci.constants.VAR_SIMULATION_SUMMARY]
        summaries[summary.time] = summary, subscribed
        if summary.arrived:
            break
    print("Loaded, inserted, arrived", summary.loaded, summary.inserted, summary.arrived)
finally:
    traci.close()

rows = {float(row.get("time")): row for row in ET.parse("vehicle-summary.xml").findall("step")}
for time, records in summaries.items():
    for record in records:
        for field, value in rows[time].attrib.items():
            assert abs(getattr(record, field) - float(value)) <= 0.005001, (time, field)
        assert record.duration == -1
print("Direct and subscribed fields match the XML summary")

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "--no-step-log"] + sys.argv[1:])
try:
    traci.simulationStep()
    summary = traci.simulation.getSummary()
    print("Timing available without output", summary.duration >= 0)
    traci.executeMove()
    partial = traci.simulation.getSummary()
    print("Last completed step during executeMove",
          (partial.time, partial.duration) == (summary.time, summary.duration))
    traci.simulationStep()
finally:
    traci.close()
