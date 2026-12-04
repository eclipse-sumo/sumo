#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import math
import os
import subprocess
import sys
from xml.etree import ElementTree

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def read_grades(filename):
    return {edge.get("id"): list(map(float, edge.get("grade").split()))
            for edge in ElementTree.parse(filename).iterfind("edge[@grade]")}


def convert(output, *args):
    subprocess.run([sumolib.checkBinary("netconvert"), "-o", output,
                    "--no-internal-links", "--no-turnarounds", *args],
                   stdout=subprocess.DEVNULL, check=True)


def check_slope(label, expected, *args, check_boundary=False):
    traci.start([sumolib.checkBinary("sumo"), "-n", "reimported.net.xml",
                 "-r", "input_routes.rou.xml", "--no-step-log", "--no-duration-log", *args])
    try:
        traci.simulationStep()
        for vehicle, grade in expected.items():
            angle = math.degrees(math.atan(grade / 100))
            assert math.isclose(traci.vehicle.getSlope(vehicle), angle, abs_tol=1e-6), vehicle
        if check_boundary:
            for _ in range(30):
                traci.simulationStep()
                if "boundary" in traci.vehicle.getIDList() and traci.vehicle.getRoadID("boundary") == "profile":
                    front = traci.vehicle.getLanePosition("boundary")
                    assert 0 < front < 20, front
                    angle = math.degrees(math.atan(.1 * front / 20))
                    assert math.isclose(traci.vehicle.getSlope("boundary"), angle, abs_tol=1e-6)
                    break
            else:
                raise AssertionError("The test vehicle did not cross the grade boundary")
    finally:
        traci.close()
    print(label)


convert("graded.net.xml", "-n", "input_nodes.nod.xml", "-e", "input_edges.edg.xml")
convert("reexported.net.xml", "-s", "graded.net.xml", "--plain-output-prefix", "graded")
convert("reimported.net.xml", "-n", "graded.nod.xml", "-e", "graded.edg.xml")
for network in ("graded.net.xml", "graded.edg.xml", "reexported.net.xml", "reimported.net.xml"):
    assert read_grades(network) == {
        "profile": [10, -5, 0], "scalar": [12], "trimmed": [6, -3], "zero": [0], "curved": [10, -5]}, network
print("Grade XML round trip")

convert("densified.net.xml", "-s", "graded.net.xml", "--geometry.max-segment-length", "20")
assert read_grades("densified.net.xml") == {
    "profile": [10, 10, -5, -5, -5, 0, 0], "scalar": [12] * 4,
    "trimmed": [6, -3, -3, -3, -3], "zero": [0] * 6, "curved": [10] * 2 + [-5] * 5}
convert("split.net.xml", "-s", "graded.net.xml", "--geometry.split")
assert sorted(read_grades("split.net.xml").values()) == [[-5], [-5], [-3], [0], [0], [6], [10], [10], [12]]
print("Grade geometry transformations")

alignment = ElementTree.Element("edges")
ElementTree.SubElement(alignment, "edge", id="alignment", **{
    "from": "curveStart", "to": "curveEnd", "shape": "10,80 40,80 40,170", "grade": "10 -5"})
ElementTree.ElementTree(alignment).write("alignment.edg.xml")
convert("extended.net.xml", "-n", "input_nodes.nod.xml", "-e", "alignment.edg.xml", "--plain.extend-edge-shape")
assert read_grades("extended.net.xml") == {"alignment": [10, 10, -5, -5]}

overlay = ElementTree.Element("edges")
reversed_edge = ElementTree.SubElement(overlay, "edge", id="alignment", **{
    "from": "curveEnd", "to": "curveStart", "shape": "40,170 40,80 10,80"})
ElementTree.ElementTree(overlay).write("reverse.edg.xml")
convert("reversed.net.xml", "-n", "input_nodes.nod.xml", "-e", "alignment.edg.xml,reverse.edg.xml")
assert read_grades("reversed.net.xml") == {"alignment": [5, -10]}
reversed_edge.set("grade", "3 -4")
ElementTree.ElementTree(overlay).write("reverse.edg.xml")
convert("override.net.xml", "-n", "input_nodes.nod.xml", "-e", "alignment.edg.xml,reverse.edg.xml")
assert read_grades("override.net.xml") == {"alignment": [3, -4]}
print("Grade endpoint extension and direction reversal")

invalid = ElementTree.parse("input_edges.edg.xml")
invalid.find("edge[@id='profile']").set("grade", "1 2 3 4 5 6 7")
invalid.write("invalid.edg.xml")
rejected = subprocess.run([sumolib.checkBinary("netconvert"), "-n", "input_nodes.nod.xml",
                           "-e", "invalid.edg.xml", "-o", "invalid.net.xml",
                           "--geometry.max-segment-length", "20"],
                          capture_output=True, text=True)
assert rejected.returncode != 0 and "one grade per input shape segment" in rejected.stderr
print("Invalid grade count rejected")

grades = {"level": 0, "constant": 12, "trimmed": -3, "zero": 0}
check_slope("Microscopic body slope", dict(grades, wholeBody=2.5, curved=-5), check_boundary=True)
check_slope("Microscopic centered slope", dict(grades, wholeBody=-5, curved=-5), "--slope-centered")
check_slope("Mesoscopic slope", dict(grades, wholeBody=-5, curved=10),
            "--mesosim", "--meso-edgelength", "5")
