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

if os.environ.get("SUMO_HOME"):
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def routes(vtype=""):
    direct = ("1fi", "1si", "2o")
    return [tuple(traci.simulation.findRoute("1fi", "2o", vType=vtype, routingMode=mode).edges) == direct
            for mode in (0, 8)]


network = ET.parse("input_net.net.xml")
for lane_element in network.iter("lane"):
    lane_element.attrib.pop("allow", None)
    lane_element.attrib.pop("disallow", None)
network.write("unrestricted.net.xml")
traci.start(
    [
        sumolib.checkBinary("sumo"),
        "-n",
        "unrestricted.net.xml",
        "-a",
        "input_additional3.add.xml",
        "--no-warnings",
        "--no-step-log",
    ]
    + sys.argv[1:]
)
try:
    assert routes() == [True, True]
    lane = "1si_1"
    neighbor = traci.lane.getAllowed("1si_0")
    traci.edge.setDisallowed("1si", "passenger", transient=True)
    assert "passenger" in traci.lane.getDisallowed(lane)
    assert routes() == [False, True]
    traci.edge.setAllowed("1si", ["all"], transient=True)
    assert routes() == [True, True]
    traci.lane.setAllowed(lane, "bus", transient=True)
    assert traci.lane.getAllowed(lane) == ("bus",)
    assert traci.lane.getAllowed("1si_0") == neighbor
    assert routes() == [False, True]
    traci.lane.setDisallowed(lane, [], transient=True)
    assert routes() == [True, True]
    traci.edge.setAllowed("1si", "bus")
    assert routes() == [False, False]
    traci.edge.setDisallowed("1si", [])
    assert routes() == [True, True]
    traci.lane.setDisallowed("1si_0", "truck", transient=True)
    traci.lane.setAllowed(lane, ["bus"])
    assert routes() == [False, False]
    traci.lane.setDisallowed(lane, [])
    assert routes() == [True, True]
    assert "truck" in traci.lane.getDisallowed("1si_0")
    traci.lane.setDisallowed("1si_0", [], transient=True)
    traci.simulationStep(3)
    traci.lane.setDisallowed(lane, "passenger", transient=True)
    assert {"bus", "passenger"} <= set(traci.lane.getDisallowed(lane))
    traci.lane.setDisallowed(lane, [], transient=True)
    assert traci.lane.getDisallowed(lane) == ("bus",)
    traci.simulationStep(7)
    assert traci.lane.getDisallowed(lane) == ()
    print("Default routing and routing mode 8 handled temporary and permanent permissions.")

    connection = network.find("./connection[@from='1si'][@to='2o']")
    connection.set("disallow", "passenger")
    network.write("restricted_connection.net.xml")
    traci.load(["-n", "restricted_connection.net.xml", "--no-warnings", "--no-step-log"] + sys.argv[1:])
    traci.vehicletype.copy("DEFAULT_VEHTYPE", "bus")
    traci.vehicletype.setVehicleClass("bus", "bus")
    assert routes() == [False, False]
    assert routes("bus") == [True, True]
    traci.lane.setDisallowed(lane, ["bus"], transient=True)
    assert routes() == [True, False]
    assert routes("bus") == [False, True]
    traci.lane.setDisallowed(lane, [], transient=True)
    assert routes() == [True, False]
    assert routes("bus") == [True, True]
    traci.lane.setAllowed(lane, ["all"])
    assert routes() == [True, True]
    assert routes("bus") == [True, True]
    print("Routing mode 8 retained the connection permissions until a permanent lane change.")
finally:
    traci.close()
