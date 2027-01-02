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

from math import isclose
from pathlib import Path
import os
import sys
from xml.etree import ElementTree

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
import sumolib  # noqa
import traci  # noqa

network = Path(__file__).resolve().parents[4] / "sumo/tls/actuated/multiNext/dualring_simple/net.net.xml"


def positions(gap, length, overrides=()):
    additional = ElementTree.parse("input_additional.add.xml")
    program = additional.find("tlLogic")
    settings = (("detector-gap", gap), ("detector-length", length)) + overrides
    for key, value in settings:
        ElementTree.SubElement(program, "param", {"key": key, "value": str(value)})
    additional.write("configured.add.xml", encoding="utf-8")
    traci.start([sumolib.checkBinary("sumo"), "-n", str(network), "-a", "configured.add.xml",
                 "--no-step-log", "--no-warnings"] + sys.argv[1:])
    try:
        result = {}
        for loop_id in traci.inductionloop.getIDList():
            if loop_id.startswith("C_1_"):
                lane = traci.inductionloop.getLaneID(loop_id)
                result[lane] = (traci.inductionloop.getPosition(loop_id), traci.lane.getLength(lane))
        return result
    finally:
        traci.close()


point = positions(0.1, 0)
assert point and all(0 < length - pos < 2 for pos, length in point.values()), point
print("Point detectors stay near the stop line")

shifted = positions(0.1, 25)
assert shifted.keys() == point.keys(), shifted
assert all(isclose(pos + 25, length) for pos, length in shifted.values()), shifted
print("Detectors shift upstream to fit their requested length")

assert positions(3, 5) == positions(3, 0)
print("Detectors stay in place when their length fits")

full_lane, point_lane = sorted(point)[:2]
overrides = (("detector-length:" + full_lane, 500), ("detector-length:" + point_lane, 0))
mixed = positions(0.1, 25, overrides)
assert mixed[full_lane][0] == 0 and mixed[point_lane] == point[point_lane], mixed
print("Lane overrides cover the whole lane or retain a point detector")
