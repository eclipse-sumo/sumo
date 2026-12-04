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

import os
from pathlib import Path
import sys
from xml.etree import ElementTree

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
import sumolib  # noqa
import traci  # noqa

network = sumo_home / "tests/sumo/tls/actuated/multiNext/dualring_simple/net.net.xml"


def record_intervals(logic_type, frequency=None, rewind=False):
    detector_file = Path("detector.xml")
    additional = ElementTree.Element("additional")
    program = ElementTree.SubElement(additional, "tlLogic", {
        "id": "C", "programID": "1", "type": logic_type, "offset": "0"
    })
    green_maximum = "11" if logic_type == "actuated" else "10"
    for duration, maximum, state in (("10", green_maximum, "rrrGGGrrrrrr"),
                                     ("3", "3", "rrryyyrrrrrr"),
                                     ("10", green_maximum, "rrrrrrrrrGGG"),
                                     ("3", "3", "rrrrrrrrryyy")):
        ElementTree.SubElement(program, "phase", {
            "duration": duration, "minDur": duration, "maxDur": maximum, "state": state
        })
    ElementTree.SubElement(program, "param", {"key": "file", "value": str(detector_file)})
    if frequency is not None:
        ElementTree.SubElement(program, "param", {"key": "freq", "value": str(frequency)})
    ElementTree.ElementTree(additional).write("configured.add.xml", encoding="utf-8")

    traci.start([sumolib.checkBinary("sumo"), "-n", str(network), "-a", "configured.add.xml",
                 "--no-step-log", "--no-warnings"] + sys.argv[1:])
    try:
        traci.trafficlight.setProgram("C", "1")
        if rewind:
            traci.simulationStep(5)
            traci.simulation.saveState("checkpoint.xml")
        if rewind and logic_type == "delay_based":
            traci.simulationStep(24)
            traci.route.add("approach", ["EC", "CW"])
            traci.vehicle.add("before_reload", "approach", departLane="0", departPos="170")
            traci.simulationStep(26)
            assert traci.lanearea.getLastStepVehicleNumber("TLSC_1_E2CollectorOn_EC_0") == 1
        else:
            traci.simulationStep(25)
        if rewind:
            traci.simulation.loadState("checkpoint.xml")
            traci.simulationStep(25)
    finally:
        traci.close()

    detector_output = ElementTree.parse(detector_file).getroot()
    detector_file.unlink()
    intervals = {}
    for interval in detector_output.iter("interval"):
        start = float(interval.attrib["begin"])
        end = float(interval.attrib["end"])
        if rewind and logic_type == "delay_based" and start == 5:
            assert float(interval.attrib["sampledSeconds"]) == 0, interval.attrib
        intervals.setdefault(interval.attrib["id"], []).append((start, end))
    assert intervals, logic_type
    return intervals


logic_types = ("actuated",) if "--mesosim" in sys.argv else ("actuated", "delay_based")
for logic_type in logic_types:
    switch_intervals = record_intervals(logic_type, rewind=True)
    expected = [(0, 10), (10, 13), (13, 23), (5, 10), (10, 13), (13, 23)]
    assert all(intervals == expected
               for intervals in switch_intervals.values()), switch_intervals
    periodic_intervals = record_intervals(logic_type, 7)
    assert periodic_intervals.keys() == switch_intervals.keys(), periodic_intervals
    assert all(intervals == [(0, 7), (7, 14), (14, 21), (21, 25)]
               for intervals in periodic_intervals.values()), periodic_intervals

print("Generated detectors report at phase changes when the frequency is omitted")
print("Restoring the simulation restarts the interval at the snapshot time")
print("An explicit detector frequency keeps periodic output")
