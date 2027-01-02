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

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def record_intervals(logic_type, frequency=None, rewind=False):
    detector_file = Path("detector.xml")
    additional = ElementTree.Element("additional")
    program = ElementTree.SubElement(additional, "tlLogic", {
        "id": "0", "programID": "1", "type": logic_type, "offset": "0"
    })
    green_maximum = "11" if logic_type == "actuated" else "10"
    for duration, maximum, state in (("10", green_maximum, "GGggrrrrGGggrrrr"),
                                     ("3", "3", "yyggrrrryyggrrrr"),
                                     ("10", green_maximum, "rrrrGGggrrrrGGgg"),
                                     ("3", "3", "rrrryyggrrrryygg")):
        ElementTree.SubElement(program, "phase", {
            "duration": duration, "minDur": duration, "maxDur": maximum, "state": state
        })
    ElementTree.SubElement(program, "param", {"key": "file", "value": str(detector_file)})
    if frequency is not None:
        ElementTree.SubElement(program, "param", {"key": "freq", "value": str(frequency)})
    ElementTree.ElementTree(additional).write("configured.add.xml", encoding="utf-8")

    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-a", "configured.add.xml",
                 "--no-step-log", "--no-warnings"] + sys.argv[1:])
    try:
        traci.trafficlight.setProgram("0", "1")
        if rewind:
            traci.simulationStep(5)
            traci.simulation.saveState("checkpoint.xml")
        if rewind and logic_type == "delay_based":
            traci.simulationStep(24)
            traci.route.add("approach", ["1si", "3o"])
            traci.vehicle.add("before_reload", "approach", departLane="0", departPos="200")
            traci.simulationStep(26)
            assert traci.lanearea.getLastStepVehicleNumber("TLS0_1_E2CollectorOn_1si_0") == 1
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
    sampled_on_1si_0 = 0.0
    for interval in detector_output.iter("interval"):
        start = float(interval.attrib["begin"])
        end = float(interval.attrib["end"])
        det_id = interval.attrib["id"]
        intervals.setdefault(det_id, []).append((start, end))
        if det_id == "TLS0_1_E2CollectorOn_1si_0":
            sampled_on_1si_0 += float(interval.attrib["sampledSeconds"])
    assert intervals, logic_type
    return intervals, sampled_on_1si_0


logic_types = ("actuated",) if "--mesosim" in sys.argv else ("actuated", "delay_based")
for logic_type in logic_types:
    switch_intervals, sampled = record_intervals(logic_type, rewind=True)
    unique_switch = sorted({tuple(v) for v in switch_intervals.values()})
    print(f"{logic_type} switch intervals: {unique_switch}")
    if logic_type == "delay_based":
        print(f"{logic_type} reloaded sampledSeconds: {sampled:.2f}")
    periodic_intervals, _ = record_intervals(logic_type, 7)
    assert periodic_intervals.keys() == switch_intervals.keys(), periodic_intervals
    unique_periodic = sorted({tuple(v) for v in periodic_intervals.values()})
    print(f"{logic_type} periodic intervals: {unique_periodic}")
