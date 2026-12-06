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

if os.environ.get("SUMO_HOME"):
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

tests_dir = Path(os.environ.get("TEXTTEST_HOME") or Path(__file__).resolve().parents[4])
network = tests_dir / "sumo/tls/actuated/short_lane/net.net.xml"


def get_detectors(keep_turn_lane=None, check_dynamic=False, detector_length=None):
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
                placement[loop_id] = (
                    traci.inductionloop.getLaneID(loop_id),
                    round(traci.inductionloop.getPosition(loop_id), 2),
                )
        dynamic_status = None
        if check_dynamic:
            traci.trafficlight.setProgram("C", "1")
            try:
                traci.trafficlight.setParameter("C", "detector-keep-turn-lane", "false")
                dynamic_status = "accepted"
            except traci.TraCIException as exc:
                assert "cannot be changed dynamically" in str(exc), exc
                dynamic_status = "rejected"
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
        return placement, detections, passages, dynamic_status
    finally:
        traci.close()


default, default_detections, default_passages, _ = get_detectors()
assert get_detectors(False) == (default, default_detections, default_passages, None)
assert default["C_1_D0.0"][0] == "NC_0" and default["C_1_D0.1"][0] == "NC_1", default

precise, precise_detections, _, dynamic_status = get_detectors(True, check_dynamic=True)
unchanged = {k for k in default if k not in ("C_1_D0.0", "C_1_D0.1")}
assert {k: precise[k] for k in unchanged} == {k: default[k] for k in unchanged}, precise
print(f"C_1_D0.0={precise['C_1_D0.0'][0]}@{precise['C_1_D0.0'][1]:.2f} "
      f"C_1_D0.1={precise['C_1_D0.1'][0]}@{precise['C_1_D0.1'][1]:.2f} "
      f"dynamic={dynamic_status}")

if "--mesosim" not in sys.argv:
    assert default_detections == {"approach", "bypass"}, default_detections
    _, _, fitting_passages, _ = get_detectors(True, detector_length=2.3)
    _, _, clipped_passages, _ = get_detectors(True, detector_length=10)
    print(f"detections={','.join(sorted(precise_detections))} "
          f"passages={len(fitting_passages)} "
          f"clipped_matches={clipped_passages == fitting_passages}")
