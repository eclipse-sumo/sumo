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


def check_meso_progress():
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net3.net.xml", "--meso-edgelength", "1000",
                 "--meso-interpolate-pos", "--no-warnings", "--no-step-log"] + sys.argv[1:])
    try:
        traci.edge.setMaxSpeed("probe", 16)
        traci.vehicletype.copy("DEFAULT_VEHTYPE", "timingTruck")
        traci.vehicletype.setVehicleClass("timingTruck", "truck")
        traci.vehicletype.setMaxSpeed("timingTruck", 20)
        traci.vehicletype.setSpeedFactor("timingTruck", 1.25)
        traci.vehicletype.setSpeedDeviation("timingTruck", 0)
        traci.route.add("timing", ["probe"])
        traci.vehicle.add("timing", "timing", typeID="timingTruck", departSpeed="max")
        traci.simulationStep(10)
        position = traci.vehicle.getLanePosition("timing")
        assert traci.vehicle.getAllowedSpeed("timing") == 20
        assert traci.lane.getMaxSpeedForClass("probe_0", "truck") == 16
        traci.lane.setMaxSpeedForClass("probe_0", "truck", 16)
        assert traci.vehicle.getAllowedSpeed("timing") == 16
        traci.simulationStep(20)
        traci.lane.setMaxSpeedForClass("probe_0", "truck", 5)
        assert traci.vehicle.getAllowedSpeed("timing") == 6.25
        length = traci.lane.getLength("probe_0")
        expected = 20 + (length - position - 10 * 16) / 6.25
        for time in range(21, 80):
            traci.simulationStep(time)
            if "timing" in traci.simulation.getArrivedIDList():
                assert abs(time - expected) <= 2, (time, expected)
                break
        else:
            raise AssertionError("truck did not leave after its class speed changed")
    finally:
        traci.close()


if "--mesosim" in sys.argv[1:]:
    check_meso_progress()
