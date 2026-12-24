#!/usr/bin/env python
# -*- coding: utf-8 -*-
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
# @date    2026-12-03

import os
import sys
from xml.etree import ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa

def write_routes(model, lookahead, slow_lane, speed_gain="1", edges="approach middle downstream"):
    with open("routes.xml", "w") as routes:
        routes.write(f"""<routes>
    <vType id="slow" maxSpeed="5" speedFactor="1" sigma="0" lcSpeedGain="0" lcKeepRight="0"/>
    <vType id="ego" laneChangeModel="{model}" speedFactor="1" sigma="0" lcSpeedGain="{speed_gain}"
           lcSpeedGainLookahead="0" lcSpeedGainDownstreamLookahead="{lookahead}"
           lcStrategic="-1" lcCooperative="0" lcKeepRight="0"/>
    <route id="full" edges="{edges}"/>
    <route id="finish" edges="downstream"/>
    <vehicle id="ego" type="ego" route="full" depart="0" departLane="0" departPos="500" departSpeed="25"/>
""")
        if slow_lane:
            routes.write('    <vehicle id="slow" type="slow" route="finish" depart="0" '
                         'departLane="0" departPos="100" departSpeed="5"/>\n')
        routes.write("</routes>\n")


binary = sumolib.checkBinary("sumo")
base = [binary, "-r", "routes.xml", "--no-step-log", "--no-duration-log"]
for model, resolution in (("LC2013", "0"), ("SL2015", "0.8")):
    for lookahead, slow_lane, closed in (
            (0, True, False), (5, True, False), (30, True, False), (30, False, False), (30, True, True)):
        write_routes(model, lookahead, slow_lane, speed_gain="1000" if closed else "1")
        traci.start(base + ["-n", "input_net.net.xml", "--lateral-resolution", resolution], stdout=sys.stdout)
        if closed:
            traci.simulationStep()
            traci.lane.setDisallowed(":merge_0_1", ["passenger"])
        traci.simulationStep(2 if closed else 9)
        print(model, lookahead, slow_lane, closed, traci.vehicle.getLaneID("ego"))
        traci.close()

network = ET.parse("input_net2.net.xml")
edges = network.getroot()
approach = edges.find("edge[@id='approach']")
downstream = edges.find("edge[@id='downstream']")
edges.remove(downstream)
edges.insert(list(edges).index(approach), downstream)
network.write("reordered.net.xml", encoding="utf-8", xml_declaration=True)

write_routes("LC2013", 30, True, speed_gain="1000", edges="approach downstream")
for net in ("input_net2.net.xml", "reordered.net.xml"):
    traci.start(base + ["-n", net], stdout=sys.stdout)
    traci.simulationStep()
    traci.vehicle.setLaneChangeMode("slow", 0)
    traci.vehicle.changeLane("slow", 1, 20)
    traci.simulationStep()
    print(net, traci.vehicle.getLaneID("ego"), traci.vehicle.getLaneID("slow"))
    traci.close()
