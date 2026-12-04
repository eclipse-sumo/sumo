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
# @date    2026-12-04

from pathlib import Path
import os
import sys
from xml.etree import ElementTree

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
import sumolib  # noqa
import traci  # noqa

network = sumo_home / "tests/sumo/tls/actuated/short_lane/net.net.xml"


def get_detectors(keep_turn_lane=None, expected_placement=None, detector_length=None):
    additional = ElementTree.Element("additional")
    program = ElementTree.parse(network).getroot().find("tlLogic")
    program.set("programID", "1")
    if keep_turn_lane is not None:
        ElementTree.SubElement(program, "param", {
            "key": "detector-keep-turn-lane", "value": str(keep_turn_lane).lower(),
        })
    if detector_length is not None:
        ElementTree.SubElement(program, "param", {"key": "detector-length:NC.80_1", "value": str(detector_length)})
    additional.append(program)
    ElementTree.ElementTree(additional).write("configured.add.xml", encoding="utf-8")
    traci.start([sumolib.checkBinary("sumo"), "-n", str(network), "-a", "configured.add.xml",
                 "--no-step-log"] + sys.argv[1:])
    try:
        placement = {}
        for loop_id in traci.inductionloop.getIDList():
            if loop_id.startswith("C_1_"):
                placement[loop_id] = (traci.inductionloop.getLaneID(loop_id), traci.inductionloop.getPosition(loop_id))
        if expected_placement is not None:
            assert placement == expected_placement, placement
        if expected_placement is not None and detector_length is None:
            traci.trafficlight.setProgram("C", "1")
            try:
                traci.trafficlight.setParameter("C", "detector-keep-turn-lane", "false")
            except traci.TraCIException as exc:
                assert "cannot be changed dynamically" in str(exc), exc
            else:
                raise AssertionError("TraCI accepted a placement change after creating the detectors")
        detections = set()
        passages = set()
        if "--mesosim" not in sys.argv:
            traci.route.add("bypass", ["NC", "gneE1"])
            traci.route.add("approach", ["NC", "NC.80", "CE"])
            traci.vehicle.add("bypass", "bypass", departLane="1", departSpeed="max")
            traci.vehicle.add("approach", "approach", depart="30", departLane="1", departSpeed="max")
            arrived = set()
            for _ in range(90):
                traci.simulationStep()
                detections.update(traci.inductionloop.getLastStepVehicleIDs("C_1_D0.1"))
                passages.update(data for data in traci.inductionloop.getVehicleData("C_1_D0.1") if data[3] >= 0)
                arrived.update(traci.simulation.getArrivedIDList())
                if arrived == {"approach", "bypass"}:
                    break
            assert arrived == {"approach", "bypass"}, arrived
        return placement, detections, passages
    finally:
        traci.close()


default, default_detections, default_passages = get_detectors()
assert get_detectors(False) == (default, default_detections, default_passages)
assert default["C_1_D0.0"][0] == "NC_0" and default["C_1_D0.1"][0] == "NC_1", default

expected = default.copy()
expected.update({"C_1_D0.0": ("NC.80_0", 0), "C_1_D0.1": ("NC.80_1", 0)})
_, precise_detections, _ = get_detectors(True, expected)
if "--mesosim" not in sys.argv:
    assert default_detections == {"approach", "bypass"}, default_detections
    assert precise_detections == {"approach"}, precise_detections
    _, _, fitting_passages = get_detectors(True, expected, 2.3)
    _, _, clipped_passages = get_detectors(True, expected, 10)
    assert len(fitting_passages) == 1 and clipped_passages == fitting_passages, clipped_passages

print("Generated detectors can stay downstream of the turn-lane split")
