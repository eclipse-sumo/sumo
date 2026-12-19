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
# @author  Codex
# @date    2026-12-13

import csv
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa


def run(application, *args):
    subprocess.run([sumolib.checkBinary(application), *args], check=True, stdout=subprocess.DEVNULL)


def check_connector(path):
    edges = ET.parse(path).findall("edge")
    connector = next(edge for edge in edges if edge.get("id") == "hop")
    assert connector.get("function") == "connector", path
    assert all(edge.get("function") != "connector" for edge in edges if edge is not connector), path


run("netconvert", "-n", "input_nodes.nod.xml", "-e", "input_edges.edg.xml",
    "-o", "initial.net.xml")
check_connector("initial.net.xml")

run("netconvert", "-s", "initial.net.xml", "-o", "reload.net.xml", "--plain-output-prefix", "plain")
check_connector("reload.net.xml")
check_connector("plain.edg.xml")

run("netconvert", "-n", "plain.nod.xml", "-e", "plain.edg.xml", "-x", "plain.con.xml", "-o", "final.net.xml")
check_connector("final.net.xml")
print("Connector survives plain XML import and both round trips.")

run("netconvert", "-s", "final.net.xml", "-o", "tabular.net.xml", "--plain-output-prefix", "tabular",
    "--output.format", "csv", "--no-warnings")
with open("tabular.edg.csv", encoding="utf-8") as stream:
    functions = {row["edge_id"]: row["edge_function"] for row in csv.DictReader(stream, delimiter=";")}
assert functions == {"east": "normal", "hop": "connector", "west": "normal"}

assert not sumolib.net.readNet("final.net.xml").hasEdge("hop")
net = sumolib.net.readNet("final.net.xml", withInternal=True, withMacroConnectors=True)
assert {edge.getID() for edge in net.getEdges(withInternal=False)} == {"west", "hop", "east"}
path, _ = net.getShortestPath(net.getEdge("west"), net.getEdge("east"), vClass="passenger")
assert [edge.getID() for edge in path] == ["west", "hop", "east"]
print("sumolib retains the connector when connector loading is enabled.")

run("duarouter", "-n", "final.net.xml", "-a", "input_additional.add.xml", "-r", "input_routes.rou.xml",
    "-o", "output.rou.xml")
vehicles = ET.parse("output.rou.xml").findall("vehicle")
assert {vehicle.get("id") for vehicle in vehicles} == {"car", "districtCar"}
for vehicle in vehicles:
    assert vehicle.find("route").get("edges") == "west hop east", vehicle.get("id")
print("Both routed vehicles retain the connector.")

for label, options in (("Microscopic", ()), ("Mesoscopic", ("--mesosim",))):
    run("sumo", "-n", "final.net.xml", "-r", "output.rou.xml", "-a", "input_additional.add.xml",
        "--no-step-log", "--tripinfo-output", "trips.xml", "--end", "60", *options)
    trips = ET.parse("trips.xml").findall("tripinfo")
    assert {trip.get("id") for trip in trips} == {"car", "districtCar"}, label
    assert all(float(trip.get("arrival")) < 60 for trip in trips), label
    print(f"{label} vehicles arrive without teleporting.")
