#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


def check_gain(name, lane, offset, width, speeds, direction, expect_gain):
    for index, speed in enumerate(speeds):
        traci.lane.setMaxSpeed("beg_%s" % index, speed)
    traci.route.add("route", ["beg"])
    traci.vehicletype.copy("DEFAULT_VEHTYPE", "controlled")
    traci.vehicletype.setWidth("controlled", width)
    traci.vehicletype.setSpeedFactor("controlled", 1)
    traci.vehicletype.setSpeedDeviation("controlled", 0)
    traci.vehicle.add(name, "route", "controlled", departLane=str(lane), departPos="30",
                      departPosLat=str(offset), departSpeed="3")
    traci.vehicle.setLaneChangeMode(name, 0)
    for _ in range(4):
        traci.simulationStep()
    gain = float(traci.vehicle.getParameter(name, "laneChangeModel.speedGainProbability" + direction))
    if expect_gain:
        assert gain > 0, (name, gain)
    else:
        assert gain == 0, (name, gain)


options = ["-n", "input_net2.net.xml", "--step-length", "0.2", "--lateral-resolution", "0.8",
           "--no-step-log", "--no-duration-log"]
traci.start([sumolib.checkBinary("sumo")] + options)
try:
    # In the offset cases the faster lanes are on the opposite side of the request under test.
    check_gain("offsetRight", 2, -2.35, 5.4, (20, 20, 5, 5), "Left", False)
    traci.load(options)
    check_gain("offsetLeft", 1, 2.35, 5.4, (5, 5, 20, 20), "Right", False)
    traci.load(options)
    check_gain("fasterLeft", 2, -0.2, 1.8, (5, 5, 5, 20), "Left", True)
    traci.load(options)
    check_gain("fasterRight", 1, 0.2, 1.8, (20, 5, 5, 5), "Right", True)
    print("Sublane speed gain stays on the correct side")
finally:
    traci.close()
