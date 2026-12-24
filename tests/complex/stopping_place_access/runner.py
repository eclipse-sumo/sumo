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

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-13

import os
import subprocess
import sys
from xml.etree import ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa


def run(app, *args):
    subprocess.run([sumolib.checkBinary(app), *args], check=True, stdout=subprocess.DEVNULL)


stops = {
    "parking": "parkingArea",
    "container": "containerStop",
    "charging": "chargingStation",
    "bus": "busStop",
    "train": "trainStop",
}
run("netconvert", "-n", "input_nodes.nod.xml", "-e", "input_edges.edg.xml", "-o", "network.net.xml")
common = ["-n", "network.net.xml", "-a", "input_additional.add.xml", "--no-step-log", "--xml-validation", "always"]
for destination, extra, element in (("routed.rou.xml", [], "walk"),
                                    ("trips.rou.xml", ["--write-trips"], "personTrip")):
    run("duarouter", *common, "-r", "input_routes.rou.xml", "-o", destination, *extra)
    people = ET.parse(destination).getroot().findall("person")
    assert {p.get("id"): p.find(element).get(stops[p.get("id")]) for p in people} == {p: p for p in stops}

for source in ("input_routes.rou.xml", "routed.rou.xml"):
    run("sumo", *common, "-r", source, "--end", "150", "--tripinfo-output", "persons.xml")
    completed = {p.get("id") for p in ET.parse("persons.xml").getroot().findall("personinfo")}
    assert completed == set(stops)

print("All five stopping-place types are reachable through access lanes.")
