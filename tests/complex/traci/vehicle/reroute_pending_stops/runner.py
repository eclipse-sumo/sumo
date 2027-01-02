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

"""Check that route replacement keeps live stops and recovers deferred declarations."""

import os
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def stops(vehicle):
    return [(stop.lane, stop.endPos, stop.duration) for stop in traci.vehicle.getStops(vehicle)]


def extend_route(vehicle):
    edges = traci.vehicle.getRoute(vehicle)
    traci.vehicle.setRoute(vehicle, edges + ("3o",))
    traci.vehicle.setRoute(vehicle, edges + ("3o", "3fi", "3si"))


net = ET.parse("input_net.net.xml")
lane = net.find(".//lane[@id='3fi_0']")
lane.attrib.pop("disallow", None)
lane.set("allow", "passenger")
net.write("stop_permissions.net.xml")
traci.start([
    sumolib.checkBinary("sumo"), "-n", "stop_permissions.net.xml", "-r", "input_routes.rou.xml",
    "--route-steps", "0", "--ignore-route-errors", "--no-step-log", "--duration-log.disable",
])
try:
    for vehicle, duration in (("updated", 9), ("cancelled", 0)):
        traci.vehicle.add(vehicle, "plain", depart="1000")
        traci.vehicle.setStop(vehicle, "2si", pos=15, duration=7)
        traci.vehicle.setStop(vehicle, "2si", pos=15, duration=duration)
        traci.vehicle.changeTarget(vehicle, "3si")
        print(vehicle, stops(vehicle))

    traci.vehicle.insertStop("mixed", 2, "1si", pos=15, duration=7)
    extend_route("mixed")
    print("mixed", stops("mixed"))

    traci.vehicle.insertStop("recovered", 2, "1si", pos=15, duration=7)
    extend_route("recovered")
    print("recovered", stops("recovered"))

    traci.vehicle.setStop("ordered", "2si", pos=15, duration=7)
    traci.vehicle.setRoute("ordered", ("2fi", "2si", "3o", "3fi", "3si", "1o", "1fi", "1si"))
    print("ordered", stops("ordered"))

    traci.vehicle.add("repeated", "loop", depart="4")
    traci.vehicle.insertStop("repeated", 1, "2fi", pos=25, duration=7)
    extend_route("repeated")
    print("repeated", stops("repeated"))

    traci.vehicle.setType("numeric", "DEFAULT_VEHTYPE")
    traci.vehicle.setStop("numeric", "1fi", pos=15, duration=7)
    route = traci.vehicle.getRoute("numeric") + ("3o", "3fi", "3si")
    traci.vehicle.setRoute("numeric", route)
    traci.vehicle.setRoute("numeric", route + ("4o", "4fi", "4si"))

    served = {"repeated": set(), "numeric": set()}
    while traci.simulation.getTime() < 900:
        traci.simulationStep()
        for vehicle in served.keys() & set(traci.vehicle.getIDList()):
            if traci.vehicle.isStopped(vehicle):
                served[vehicle].add(traci.vehicle.getRouteIndex(vehicle))
    for vehicle, indices in served.items():
        print(vehicle, "served route indices", sorted(indices))
finally:
    traci.close()
