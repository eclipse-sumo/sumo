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

network = Path(__file__).resolve().parents[4] / "sumo/tls/actuated/multiNext/dualring_simple/net.net.xml"
ordinary_detectors = ("C_1_D0.0", "C_1_D1.0")


def phase_trace(parameters, detectors):
    additional = ElementTree.parse("input_additional.add.xml")
    signal_program = additional.find("tlLogic")
    for phase, detector_ids in parameters:
        ElementTree.SubElement(signal_program, "param", {"key": f"phase-detectors:{phase}", "value": detector_ids})
    additional.write("configured.add.xml", encoding="utf-8")

    traci.start([sumolib.checkBinary("sumo"), "-n", str(network), "-a", "configured.add.xml",
                 "--no-step-log", "--no-warnings", "--end", "20"] + sys.argv[1:])
    try:
        for detector_id in detectors:
            traci.inductionloop.overrideTimeSinceDetection(detector_id, 0)
        traci.simulationStep(6)
        selected = traci.trafficlight.getPhase("C")
        if "busDemand" in detectors:
            traci.inductionloop.overrideTimeSinceDetection("busDemand", 0)
        traci.simulationStep(11)
        return selected, traci.trafficlight.getPhase("C")
    finally:
        traci.close()


for label, parameters, detectors, expected in (
    ("ordinary tie", (), ordinary_detectors, 1),
    ("external request", ((3, "busDemand"),), ("busDemand",), 3),
    ("one additional vote", ((3, "busDemand"),), ordinary_detectors + ("busDemand",), 3),
    ("duplicate IDs", ((1, "competingDemand"), (3, "busDemand busDemand")), ("busDemand", "competingDemand"), 1),
    ("already controlling", ((3, "D1.0"),), ordinary_detectors, 1),
):
    selected, after_minimum = phase_trace(parameters, detectors)
    print(label, selected, after_minimum)
    assert selected == expected, (label, selected)
    if label == "external request":
        assert after_minimum == 4, after_minimum
