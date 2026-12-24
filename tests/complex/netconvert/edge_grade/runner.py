#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
# @date    2026-12-10

import csv
import math
import os
import subprocess
import sys
from xml.etree import ElementTree

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def read_grades(filename):
    return {edge.get("id"): float(edge.get("grade"))
            for edge in ElementTree.parse(filename).iterfind("edge[@grade]")}


def convert(output, *args):
    subprocess.run([sumolib.checkBinary("netconvert"), "-o", output,
                    "--no-internal-links", "--no-turnarounds", *args],
                   stdout=subprocess.DEVNULL, check=True)


def check_slope(vehicle, grade):
    slope = traci.vehicle.getSlope(vehicle)
    degrees = math.degrees(math.atan(grade / 100))
    assert math.isclose(slope, degrees, abs_tol=1e-6), (vehicle, slope, degrees)


def simulate(label, expected, *args, boundary_grade=None):
    traci.start([sumolib.checkBinary("sumo"), "-n", "reimported.net.xml",
                 "-r", "input_routes.rou.xml", "--no-step-log", "--no-duration-log", *args])
    try:
        traci.simulationStep()
        for vehicle, grade in expected.items():
            check_slope(vehicle, grade)
        if boundary_grade is not None:
            for _ in range(60):
                traci.simulationStep()
                if "boundary" in traci.vehicle.getIDList() and traci.vehicle.getRoadID("boundary") == "profile":
                    front = traci.vehicle.getLanePosition("boundary")
                    assert 0 <= front < 10, front
                    check_slope("boundary", boundary_grade)
                    break
            else:
                raise AssertionError("The test vehicle did not cross into the graded edge")
    finally:
        traci.close()
    print(label)


convert("graded.net.xml", "-n", "input_nodes.nod.xml", "-e", "input_edges.edg.xml")
convert("reexported.net.xml", "-s", "graded.net.xml", "--plain-output-prefix", "graded")
convert("reimported.net.xml", "-n", "graded.nod.xml", "-e", "graded.edg.xml")
grades = {"profile": 10.25, "scalar": 12, "trimmed": -3, "zero": 0, "curved": -5}
for network in ("graded.net.xml", "graded.edg.xml", "reexported.net.xml", "reimported.net.xml"):
    assert read_grades(network) == grades, network
print("Signed scalar grade survives XML round trips")

convert("tabular.net.xml", "-s", "graded.net.xml", "--plain-output-prefix", "tabular",
        "--output.format", "csv", "--no-warnings")
with open("tabular.edg.csv", encoding="utf-8") as stream:
    rows = list(csv.DictReader(stream, delimiter=";"))
assert rows[0]["edge_id"] == "a_ungraded" and not rows[0]["edge_grade"]
assert {row["edge_id"]: float(row["edge_grade"]) for row in rows if row["edge_grade"]} == grades
print("Plain CSV retains grades when the first edge has an empty value")

convert("densified.net.xml", "-s", "graded.net.xml", "--geometry.max-segment-length", "20")
assert read_grades("densified.net.xml") == grades
convert("split.net.xml", "-s", "graded.net.xml", "--geometry.split")
assert sorted(read_grades("split.net.xml").values()) == [-5, -5, -3, -3, 0, 10.25, 10.25, 10.25, 12]
convert("geometry_join.net.xml", "-s", "graded.net.xml", "--geometry.remove")
assert read_grades("geometry_join.net.xml") == grades
parallel = ElementTree.Element("edges")
ElementTree.SubElement(parallel, "edge", id="first", **{"from": "curveStart", "to": "curveEnd", "grade": "-5"})
second = ElementTree.SubElement(parallel, "edge", id="second", **
                                {"from": "curveStart", "to": "curveEnd", "grade": "-5"})
ElementTree.ElementTree(parallel).write("parallel.edg.xml")
convert("joined.net.xml", "-n", "input_nodes.nod.xml", "-e", "parallel.edg.xml", "--edges.join")
assert list(read_grades("joined.net.xml").values()) == [-5]
second.set("grade", "0")
ElementTree.ElementTree(parallel).write("parallel.edg.xml")
convert("separate.net.xml", "-n", "input_nodes.nod.xml", "-e", "parallel.edg.xml", "--edges.join")
assert read_grades("separate.net.xml") == {"first": -5, "second": 0}
print("Grade survives geometric changes and prevents incompatible joins")

alignment = ElementTree.Element("edges")
ElementTree.SubElement(alignment, "edge", id="alignment", **{
    "from": "curveStart", "to": "curveEnd", "shape": "0,80 40,80 40,180", "grade": "-5"})
ElementTree.ElementTree(alignment).write("alignment.edg.xml")
overlay = ElementTree.Element("edges")
edge = ElementTree.SubElement(overlay, "edge", id="alignment", **{
    "from": "curveEnd", "to": "curveStart", "shape": "40,180 40,80 0,80"})
ElementTree.ElementTree(overlay).write("reverse.edg.xml")
convert("reversed.net.xml", "-n", "input_nodes.nod.xml", "-e", "alignment.edg.xml,reverse.edg.xml")
assert read_grades("reversed.net.xml") == {"alignment": 5}
edge.set("grade", "0")
ElementTree.ElementTree(overlay).write("reverse.edg.xml")
convert("override.net.xml", "-n", "input_nodes.nod.xml", "-e", "alignment.edg.xml,reverse.edg.xml")
assert read_grades("override.net.xml") == {"alignment": 0}
print("Direction reversal changes the sign and accepts a new override")

invalid = ElementTree.parse("input_edges.edg.xml")
invalid.find("edge[@id='profile']").set("grade", "1 2")
invalid.write("invalid.edg.xml")
rejected = subprocess.run([sumolib.checkBinary("netconvert"), "-n", "input_nodes.nod.xml",
                           "-e", "invalid.edg.xml", "-o", "invalid.net.xml"],
                          capture_output=True, text=True)
assert rejected.returncode != 0 and "grade" in rejected.stderr, rejected.stderr
invalid_net = ElementTree.parse("graded.net.xml")
invalid_net.find("edge[@id='profile']").set("grade", "NaN")
invalid_net.write("invalid_input.net.xml")
for command in (
        [sumolib.checkBinary("netconvert"), "-s", "invalid_input.net.xml", "-o", "invalid.net.xml"],
        [sumolib.checkBinary("sumo"), "-n", "invalid_input.net.xml"]):
    rejected = subprocess.run(command, capture_output=True, text=True)
    assert rejected.returncode != 0 and "grade" in rejected.stderr.lower(), rejected.stderr
print("Grade lists and non-finite values are rejected")

slope_grades = {"near": 10.25, "far": 10.25, "constant": 12, "trimmed": -3, "zero": 0, "curved": -5, "geometry": 8}
simulate("Microscopic slope follows the front edge", slope_grades, "--step-length", "0.5", boundary_grade=10.25)
simulate("Centered microscopic slope follows the center edge", slope_grades,
         "--step-length", "0.5", "--slope-centered", boundary_grade=0)
simulate("Mesoscopic slope", slope_grades, "--mesosim", "--meso-edgelength", "5")
