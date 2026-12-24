#!/usr/bin/env python
# -*- coding: utf-8 -*-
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


def check_route(type_id, direct):
    for mode in (0, 1):
        route = traci.simulation.findRoute(
            "A0B0", "C0D0", type_id, routingMode=mode
        ).edges
        assert route and ("B0C0" in route) == direct, (type_id, mode, route)


network = ET.parse("input_net4.net.xml")
ET.SubElement(network.find("edge[@id='B0C0']"), "param", key="height", value="3")
network.write("restricted.net.xml", encoding="utf-8")
args = [
    "-n",
    "restricted.net.xml",
    "-r",
    "input_routes.rou.xml",
    "--no-step-log",
] + sys.argv[1:]
traci.start([sumolib.checkBinary("sumo")] + args)
for algorithm in ("dijkstra", "astar", "CCH"):
    traci.load(
        args
        + ["--restriction-params", "height,weight", "--routing-algorithm", algorithm]
    )
    check_route("tall", False)
    check_route("short", True)
    check_route("DEFAULT_VEHTYPE", True)
    traci.vehicletype.copy("short", "loaded")
    traci.vehicletype.setParameter("loaded", "weight", "11")
    traci.edge.setParameter("B0C0", "weight", "10")
    check_route("loaded", False)
    traci.simulationStep()
    check_route("loaded", False)
    traci.vehicletype.setParameter("loaded", "weight", "10")
    check_route("loaded", True)

    traci.route.add("direct", ["A0B0", "B0C0", "C0D0"])
    traci.vehicle.add("test", "direct", typeID="short")
    traci.simulationStep()
    traci.edge.setParameter("B0C0", "height", "2")
    traci.vehicle.rerouteTraveltime("test")
    assert "B0C0" not in traci.vehicle.getRoute("test")
    traci.edge.setParameter("B0C0", "height", "4")
    check_route("tall", True)
    print(algorithm, "route queries and rerouting passed")

traci.load(args)
traci.edge.setParameter("B0C0", "height", "1")
check_route("tall", True)
print("Restrictions disabled on reload")
traci.close()
