#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2001-2026 German Aerospace Center (DLR) and others.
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
# @author  OpenAI Codex
# @date    2026-12-04

import os
import subprocess
import sys
from collections import defaultdict
from xml.etree import ElementTree

sys.path.insert(0, os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa


def convert(output, options):
    subprocess.run([sumolib.checkBinary("netconvert"), "--no-internal-links",
                    "--no-turnarounds", "-o", output] + options, check=True, stdout=subprocess.DEVNULL)
    return ElementTree.parse(output).getroot()


def edge_paths(net, starts):
    edges = {edge.get("id"): edge for edge in net.findall("edge")}
    next_edges = defaultdict(set)
    for connection in net.findall("connection"):
        next_edges[connection.get("from")].add(connection.get("to"))
    paths = {}
    for start in starts:
        path = [edges[start]]
        successor = next_edges[start]
        while successor:
            assert len(successor) == 1
            next_id, = successor
            assert edges[next_id] not in path
            path.append(edges[next_id])
            successor = next_edges[next_id]
        paths[start] = path
    return paths


inputs = ["-n", "input_nodes.nod.xml", "-e", "input_edges.edg.xml"]
base = convert("base.net.xml", inputs)
starts = ("road", "return", "short", "loaded", "curve", "eastbound", "westbound",
          "offsetForward", "offsetReverse")
assert set(starts) == {edge.get("id") for edge in base.findall("edge")}
limit = ["--max-edge-length", "2000"]
split = convert("split.net.xml", inputs + limit)
paths = edge_paths(split, starts)
for start, count in (("road", 2), ("return", 2), ("loaded", 2), ("curve", 3)):
    assert len(paths[start]) == count, start
    assert all(abs(float(edge.find("lane").get("length")) - 1500) < 0.02 for edge in paths[start]), start
assert len(paths["short"]) == 1
assert paths["road"][0].get("to") == paths["return"][0].get("to")
assert all(edge.get("routingType") == "narrow" for edge in paths["road"])
assert len(paths["road"][1].findall("lane")) == 2
assert all(lane.get("speed") == "20.00" for lane in paths["road"][1].findall("lane"))
assert "1000.00,-4.00" in paths["road"][0].find("lane").get("shape")
assert "2000.00,-4.00" in paths["road"][1].find("lane").get("shape")
for forward, backward in zip(paths["road"], reversed(paths["return"])):
    forward_lane = forward.findall("lane")[-1]
    backward_lane = backward.findall("lane")[-1]
    assert forward_lane.find("neigh").get("lane") == backward_lane.get("id")
    assert backward_lane.find("neigh").get("lane") == forward_lane.get("id")
for direction, first_distance in (("eastbound", 1000), ("westbound", -5800)):
    assert len(paths[direction]) == 3
    for index, edge in enumerate(paths[direction]):
        assert float(edge.find("lane").get("length")) == 1600
        assert float(edge.get("distance")) == first_distance + index * 1600
for forward, backward in zip(paths["eastbound"], reversed(paths["westbound"])):
    assert forward.get("bidi") == backward.get("id")
    assert backward.get("bidi") == forward.get("id")
offset_forward = paths["offsetForward"]
offset_reverse = paths["offsetReverse"]
assert len(offset_forward) == len(offset_reverse) == 3
for forward, backward in zip(offset_forward, reversed(offset_reverse)):
    assert forward.get("from") == backward.get("to") and forward.get("to") == backward.get("from")
    forward_lane = forward.find("lane")
    backward_lane = backward.find("lane")
    assert abs(float(forward_lane.get("length")) - 4000 / 3) < 0.02
    assert abs(float(backward_lane.get("length")) - 4000 / 3) < 0.02
    assert forward_lane.find("neigh").get("lane") == backward_lane.get("id")
    assert backward_lane.find("neigh").get("lane") == forward_lane.get("id")
forward_y = [float(point.split(",")[1])
             for edge in offset_forward for point in edge.find("lane").get("shape").split()]
reverse_y = [float(point.split(",")[1])
             for edge in offset_reverse for point in edge.find("lane").get("shape").split()]
assert max(forward_y) > 8000 and min(reverse_y) < 8000
stop_input = inputs + limit + ["--ptstop-files", "input_additional.add.xml",
                               "--ptstop-output.no-bidi", "--ptstop-output"]
convert("stops.net.xml", stop_input + ["stops.add.xml"])
stops = {stop.get("id"): stop for stop in ElementTree.parse("stops.add.xml").getroot()}
assert stops["later"].get("lane") == paths["road"][1].find("lane").get("id")
assert float(stops["later"].get("startPos")) == 800
assert float(stops["later"].get("endPos")) == 815
assert stops["spanning"].get("lane") == paths["road"][1].find("lane").get("id")
assert float(stops["spanning"].get("startPos")) == 0
assert float(stops["spanning"].get("endPos")) == 10
assert stops["railMiddle"].get("lane") == paths["eastbound"][1].find("lane").get("id")
assert float(stops["railMiddle"].get("startPos")) == 700
access = stops["railMiddle"].find("access")
assert access.get("lane") == paths["road"][1].find("lane").get("id")
assert float(access.get("pos")) == 900
assert float(access.get("length")) == 42
for rename in (["--numerical-ids"], ["--prefix.edge", "pre_"],
               ["--numerical-ids.edge-start", "10", "--prefix.edge", "1"]):
    renamed = convert("stops-renamed.net.xml", stop_input + ["stops-renamed.add.xml"] + rename)
    lane_ids = {lane.get("id") for lane in renamed.findall("edge/lane")}
    neighbors = {lane.get("id"): lane.find("neigh").get("lane") for lane in renamed.findall("edge/lane")
                 if lane.find("neigh") is not None}
    assert len(neighbors) == 10
    assert all(neighbors[other] == lane for lane, other in neighbors.items())
    renamed_stops = {stop.get("id"): stop for stop in ElementTree.parse("stops-renamed.add.xml").getroot()}
    assert set(renamed_stops) == set(stops)
    for stop_id, stop in renamed_stops.items():
        assert stop.get("lane") in lane_ids
        assert float(stop.get("startPos")) == float(stops[stop_id].get("startPos"))
    renamed_access = renamed_stops["railMiddle"].find("access")
    assert renamed_access.get("lane") == renamed_stops["later"].get("lane")
    assert float(renamed_access.get("pos")) == 900
reimport = convert("reimport.net.xml", ["-s", "split.net.xml"] + limit)
assert {edge.get("id") for edge in reimport.findall("edge")} == {edge.get("id") for edge in split.findall("edge")}
print("Even splits preserve lanes, reverse connectivity and short edges.")
print("Loaded stops and rail kilometrage use positions on the split edges.")

osm_input = ["--osm-files", "osm.xml", "--simple-projection", "--parking-output"]
convert("parking-original.net.xml", osm_input + ["parking-original.add.xml"])
convert("parking-split.net.xml", osm_input + ["parking-split.add.xml", "--max-edge-length", "120"])
original = ElementTree.parse("parking-original.add.xml").findall("parkingArea")
areas = ElementTree.parse("parking-split.add.xml").findall("parkingArea")
assert len(original) == 1 and len(areas) == 2
assert sum(int(area.get("roadsideCapacity")) for area in areas) == int(original[0].get("roadsideCapacity"))
assert areas[0].get("id") == original[0].get("id")
assert areas[0].get("startPos") == "5" and areas[0].get("endPos") is None
assert areas[1].get("startPos") == "0" and areas[1].get("endPos") == "-5"
numeric = convert("parking-numeric.net.xml", osm_input + ["parking-numeric.add.xml", "--max-edge-length", "120",
                                                           "--numerical-ids.edge-start", "10", "--prefix.edge", "1"])
numeric_lanes = {lane.get("id") for lane in numeric.findall("edge/lane")}
numeric_areas = ElementTree.parse("parking-numeric.add.xml").findall("parkingArea")
assert {area.get("id"): area.get("roadsideCapacity") for area in numeric_areas} == {
    area.get("id"): area.get("roadsideCapacity") for area in areas}
assert {area.get("lane") for area in numeric_areas} <= numeric_lanes
print("Parking areas extend along both parts of the split road.")

district = convert("visum-split.net.xml", ["--visum-file", "visum.net", "--visum.no-connectors",
                                           "--polygon-output", "districts.add.xml"] + limit)
district_paths = edge_paths(district, ("100", "200"))
taz = ElementTree.parse("districts.add.xml").find("taz")
sources = {item.get("id"): float(item.get("weight")) for item in taz.findall("tazSource")}
sinks = {item.get("id"): float(item.get("weight")) for item in taz.findall("tazSink")}
assert sources == {"100": 0.75, "200": 0.25}
assert sinks == {district_paths["100"][-1].get("id"): 0.60, "200": 0.40}
print("Traffic assignment zones retain their source and sink weights.")
