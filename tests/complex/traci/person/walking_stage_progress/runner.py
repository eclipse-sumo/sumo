#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License, v. 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import math
import os
import sys
from xml.etree import ElementTree

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def check_distance(person_id, edges, depart_pos, forward):
    edge_index = edges.index(traci.person.getRoadID(person_id))
    lane_pos = traci.person.getLanePosition(person_id)
    if edge_index == 0:
        distance = abs(lane_pos - depart_pos)
    else:
        first_length = traci.lane.getLength(edges[0] + "_0")
        second_length = traci.lane.getLength(edges[1] + "_0")
        distance = first_length - depart_pos + lane_pos if forward else depart_pos + second_length - lane_pos
    measured = traci.person.getStage(person_id).length
    assert math.isclose(measured, distance, abs_tol=0.0005), (person_id, measured, distance)
    return measured


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "-r", "input_routes.rou.xml",
             "--pedestrian.model", "nonInteracting", "--save-state.transportables", "--no-step-log"] + sys.argv[1:])
try:
    walks = [("forward", ["SC", "CN"], 10, True), ("backward", ["CN", "SC"], 81.95, False)]
    meso = traci.simulation.getOption("mesosim") == "true"
    traci.person.add("uTurn", "SC", 0)
    traci.person.appendWalkingStage("uTurn", ["SC", "CS", "CN"], 20, speed=2)
    if not meso:
        traci.person.add("dynamic", "SC", 10)
        traci.person.appendWalkingStage("dynamic", ["SC", "CN"], 20, speed=2)

    traci.simulationStep(6)
    assert traci.person.getRoadID("uTurn") == "CS"
    check_distance("uTurn", ["SC", "CS"], 0, False)
    traci.person.remove("uTurn")
    print("A zero-distance U-turn edge does not add to walking distance.")

    if not meso:
        first_edge = check_distance("dynamic", ["SC", "CN"], 10, True)
        traci.simulation.saveState("walking-first.xml")
        traci.simulation.loadState("walking-first.xml")
        restored = check_distance("dynamic", ["SC", "CN"], 10, True)
        assert math.isclose(first_edge, restored, abs_tol=0.0005)
        traci.person.remove("dynamic")
        print("Restoring the first edge preserves an explicit departure position.")
    for time, edge_index in ((6, 0), (45, 1)):
        if time > traci.simulation.getTime():
            traci.simulationStep(time)
        for person_id, edges, depart_pos, forward in walks:
            assert traci.person.getRoadID(person_id) == edges[edge_index]
            check_distance(person_id, edges, depart_pos, forward)
    print("Active stage distances follow positions in both travel directions.")

    if not meso:
        traci.simulation.saveState("walking-progress.xml")
        traci.simulation.loadState("walking-progress.xml")
        for person_id, edges, depart_pos, forward in walks:
            check_distance(person_id, edges, depart_pos, forward)

        legacy = ElementTree.parse("walking-progress.xml")
        for person in legacy.findall(".//person"):
            state = person.get("state").split()
            progress_index = state.index("progress")
            del state[progress_index:progress_index + 3]
            person.set("state", " ".join(state))
        legacy.write("walking-progress-legacy.xml")
        traci.simulation.loadState("walking-progress-legacy.xml")
        for person_id, edges, depart_pos, forward in walks:
            check_distance(person_id, edges, depart_pos, forward)
        print("Restoring new and legacy states preserves distance on these routes.")
finally:
    traci.close()


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net3.net.xml",
             "--pedestrian.model", "striping", "--pedestrian.striping.dawdling", "0",
             "--no-step-log"] + sys.argv[1:])
try:
    traci.person.add("ped", "SC", 67)
    traci.person.appendWalkingStage("ped", ["SC", "CN"], 20, speed=2)
    previous_distance = 0
    for time in (6, 10, 11, 15, 44, 46, 53, 56):
        traci.simulationStep(time)
        distance = traci.person.getStage("ped").length
        assert distance >= previous_distance, (time, previous_distance, distance)
        if time == 11:
            assert traci.person.getLaneID("ped").startswith(":")
            internal_distance = distance
            internal_position = traci.person.getLanePosition("ped")
        elif time == 15:
            assert math.isclose(distance - internal_distance, traci.person.getLanePosition("ped") - internal_position)
        previous_distance = distance
    assert traci.person.getRoadID("ped") == "CN"
    print("Distance stays cumulative across walking areas and crossings.")
finally:
    traci.close()
