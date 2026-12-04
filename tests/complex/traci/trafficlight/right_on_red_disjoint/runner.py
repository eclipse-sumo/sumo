#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2023-2026 German Aerospace Center (DLR) and others.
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

"""Check phase-dependent yielding between straight and right-turning traffic."""

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib
import traci


def build_network(connections, output):
    subprocess.check_call([
        sumolib.checkBinary("netconvert"), "-n", "input_nodes.nod.xml", "-e", "input_edges.edg.xml",
        "-x", connections, "--no-turnarounds", "--junctions.small-radius", "3", "-o", output,
    ], stdout=subprocess.DEVNULL)


def crossing_network():
    tree = ET.parse("input_connections.con.xml")
    tree.find("./connection[@from='SC'][@to='CN']").set("toLane", "0")
    tree.write("crossing.con.xml")
    build_network("crossing.con.xml", "crossing.net.xml")


def target_phase():
    signals = traci.trafficlight.getControlledLinks("C")
    straight_index = next(i for i, links in enumerate(signals) if any(link[0] == "SC_0" for link in links))
    turn_index = next(i for i, links in enumerate(signals)
                      if any(link[0] == "EC_0" and link[1] == "CN_0" for link in links))
    program = traci.trafficlight.getAllProgramLogics("C")[0]
    index, state = next((i, phase.state) for i, phase in enumerate(program.phases)
                        if phase.state[straight_index] == "G" and phase.state[turn_index] == "s")
    return index, state[:straight_index] + "g" + state[straight_index + 1:]


def run(label, network, mode, turn_lane="0", straight_pos="65", turn_pos="80"):
    traci.start([
        sumolib.checkBinary("sumo"), "-n", network, "-r", "input_routes.rou.xml",
        "--step-length", "0.25", "--no-step-log", "--duration-log.disable",
    ])
    try:
        phase, permissive = target_phase()
        if mode == "off":
            traci.trafficlight.setProgram("C", "off")
        elif mode == "protected":
            traci.trafficlight.setPhase("C", phase)
        elif mode == "permissive":
            traci.trafficlight.setRedYellowGreenState("C", permissive)
        traci.vehicle.add("straight", "straight", "deterministic", departLane="0",
                          departPos=straight_pos, departSpeed="max")
        traci.vehicle.add("turn", "turn", "deterministic", departLane=turn_lane,
                          departPos=turn_pos, departSpeed="max")
        entered = {}
        while traci.simulation.getTime() < 12 and len(entered) < 2:
            traci.simulationStep()
            for vehicle in traci.vehicle.getIDList():
                if vehicle in entered or not traci.vehicle.getLaneID(vehicle).startswith(":"):
                    continue
                entered[vehicle] = traci.simulation.getTime()
                if mode == "committed" and vehicle == "turn":
                    traci.trafficlight.setRedYellowGreenState("C", permissive)
        print(label, entered.get("straight"), entered.get("turn"))
    finally:
        traci.close()


build_network("input_connections.con.xml", "disjoint.net.xml")
crossing_network()
run("Protected", "disjoint.net.xml", "protected")
run("Permissive", "disjoint.net.xml", "permissive")
run("Off", "disjoint.net.xml", "off", straight_pos="55", turn_pos="55")
run("Same lane", "disjoint.net.xml", "permissive", turn_lane="1")
run("Crossing", "crossing.net.xml", "permissive", turn_lane="1", straight_pos="55", turn_pos="55")
run("Committed turn", "disjoint.net.xml", "committed")
