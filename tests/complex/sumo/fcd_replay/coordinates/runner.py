#!/usr/bin/env python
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

from math import isclose
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
from sumolib import checkBinary  # noqa
import traci  # noqa


NET = Path(__file__).resolve().parents[4] / "netconvert/function/projection/simple/net.netconvert"
COMMON = [checkBinary("sumo"), "-n", str(NET), "--no-step-log", "--no-duration-log",
          "--precision.geo", "10"]
STEPS = 7


def record(name, mode=None):
    flags = ["--fcd-output." + mode] if mode else []
    traci.start(COMMON + ["--fcd-output", name] + flags, numRetries=3)
    try:
        traci.route.add("route", ["o"])
        traci.vehicle.add("car", "route", departPos="50", departSpeed="6")
        traci.person.add("walker", "o", 20)
        traci.person.appendWalkingStage("walker", ["o"], 400, speed=1.1)
        for _ in range(STEPS):
            traci.simulationStep()
    finally:
        traci.close()


def replay(name, mode=None):
    flags = ["--device.fcd-replay." + mode] if mode else []
    output = "replay-" + name
    traci.start(COMMON + ["--device.fcd-replay.files", name, "--fcd-output", output] + flags, numRetries=3)
    try:
        for _ in range(STEPS):
            traci.simulationStep()
    finally:
        traci.close()
    return output


def positions(name):
    return {(step.get("time"), obj.tag, obj.get("id")): (float(obj.get("x")), float(obj.get("y")))
            for step in ET.parse(name).getroot() if step.tag == "timestep"
            for obj in step if obj.tag in ("vehicle", "person")}


record("cartesian.xml")
expected = positions(replay("cartesian.xml"))
assert {key[1] for key in expected} == {"vehicle", "person"}
for mode in ("geo", "utm"):
    name = mode + ".xml"
    record(name, mode)
    actual = positions(replay(name, mode))
    assert actual.keys() == expected.keys(), (mode, set(actual) ^ set(expected))
    for key in actual:
        assert all(isclose(a, b, abs_tol=0.02) for a, b in zip(actual[key], expected[key])), (mode, key)
    print("Vehicle and pedestrian positions match in the %s replay." % mode)

# A malformed sample does not interrupt the remaining recording.
invalid = ET.parse("geo.xml")
first_vehicle = next(invalid.getroot().iter("vehicle"))
first_vehicle.set("y", "91")
invalid.write("invalid.xml")
remaining = positions(replay("invalid.xml", "geo"))
last_vehicle = max(key for key in expected if key[1] == "vehicle")
assert all(isclose(a, b, abs_tol=0.02) for a, b in zip(remaining[last_vehicle], expected[last_vehicle]))
print("Replay continued after an invalid geographic sample.")
