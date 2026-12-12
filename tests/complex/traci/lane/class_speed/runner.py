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

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


net = ET.parse("input_net2.net.xml")
road_type = ET.Element("type", id="approach")
ET.SubElement(road_type, "restriction", vClass="truck", speed="8")
net.getroot().insert(1, road_type)
for edge in ("EC", "WC"):
    net.find("edge[@id='%s']" % edge).set("type", "approach")
net.find("edge[@id='EC']/lane[@index='1']").set("disallow", "truck")
net.write("typed.net.xml")

traci.start(
    [
        sumolib.checkBinary("sumo"),
        "-n",
        "typed.net.xml",
        "-r",
        "input_routes.rou.xml",
        "--meso-lane-queue",
        "--no-warnings",
        "--no-step-log",
    ]
    + sys.argv[1:]
)
try:
    lane = traci.lane
    traci.simulationStep()
    print("initial truck limit", lane.getMaxSpeedForClass("EC_0", "truck"))
    lane.setMaxSpeedForClass("EC_0", "truck", 2)
    var = traci.constants.LANE_MAXSPEED_FOR_CLASS
    lane.subscribe("EC_0", [var], parameters={var: "truck"})
    print("subscribed truck limit", lane.getSubscriptionResults("EC_0")[var])
    print("truck limits", [lane.getMaxSpeedForClass(key, "truck") for key in ("EC_0", "EC_1", "WC_0")])
    print("vehicle limits", [traci.vehicle.getAllowedSpeed(key) for key in ("truck", "car")])
    print("passenger uses lane speed", lane.getMaxSpeedForClass("EC_0", "passenger") == lane.getMaxSpeed("EC_0"))
    arrivals = {}
    for _ in range(120):
        traci.simulationStep()
        for veh in traci.simulation.getArrivedIDList():
            arrivals[veh] = traci.simulation.getTime()
        if len(arrivals) == 2:
            break
    print(
        "both arrived with slower truck", set(arrivals) == {"truck", "car"} and arrivals["car"] < 25 < arrivals["truck"]
    )
    lane.setMaxSpeedForClass("EC_0", "truck", -1)
    lane.setMaxSpeedForClass("EC_0", "bus", 5)
    lane.setMaxSpeedForClass("EC_0", "bus", -1)
    print("restored limits", [lane.getMaxSpeedForClass("EC_0", v) for v in ("truck", "bus")])
    for vclass, speed in [("badClass", 1), ("truck", -2), ("truck", float("nan")), ("truck", float("inf"))]:
        try:
            lane.setMaxSpeedForClass("EC_0", vclass, speed)
        except traci.TraCIException:
            continue
        raise AssertionError("accepted invalid class speed")
    print("invalid edits preserved limit", lane.getMaxSpeedForClass("EC_0", "truck") == 8)
finally:
    traci.close()
