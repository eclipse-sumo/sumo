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

import os
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.insert(0, str(sumo_home / "tools"))
import sumolib  # noqa


fixture = sumo_home / "tests" / "sumo" / "rail" / "rail_signal" / "crossing_direct_guard"


def run(label, first_speed, second_speed, delayed=False, reverse=False, ballistic=False, nearby_second=False):
    routes = ElementTree.parse(fixture / "input_routes.rou.xml")
    root = routes.getroot()
    first, second = root.findall("trip")
    first.set("departSpeed", first_speed)
    if second_speed is None:
        root.remove(second)
    else:
        second.set("departSpeed", second_speed)
        if nearby_second:
            second.set("from", "E6")
            second.set("departPos", "134")
        if reverse:
            root.remove(first)
            root.append(first)
    routes.write("insertion.rou.xml")
    args = [sumolib.checkBinary("sumo"), "-n", str(fixture / "net.net.xml"), "-r", "insertion.rou.xml",
            "--no-step-log", "--no-duration-log", "--tripinfo-output", "tripinfos.xml", "-e", "90"]
    if ballistic:
        args.append("--step-method.ballistic")
    result = subprocess.run(args, capture_output=True, text=True, check=True)
    trips = {row.get("id"): row for row in ElementTree.parse("tripinfos.xml").getroot()}
    assert len(trips) == (1 if second_speed is None else 2), label
    assert "emergency braking" not in result.stderr, (label, result.stderr)
    assert "collision" not in result.stderr, (label, result.stderr)
    for trip, speed in ((first, first_speed), (second, second_speed)):
        if speed is None:
            continue
        row = trips[trip.get("id")]
        if speed != "max":
            assert float(row.get("departSpeed")) == float(speed), label
        elif float(row.get("depart")) == 0:
            assert float(row.get("departSpeed")) == 44.44, label
    departures = [float(row.get("depart")) for row in trips.values()]
    if delayed:
        assert min(departures) == 0 < max(departures), label
    else:
        assert departures == [0] * len(departures), label
    print(label)


run("Maximum-speed crossing", "max", "max", delayed=True)
run("Maximum-speed crossing, reversed order", "max", "max", delayed=True, reverse=True)
run("Fixed-speed crossing", "44.44", "44.44", delayed=True)
run("Fixed-speed crossing, reversed order", "44.44", "44.44", delayed=True, reverse=True, ballistic=True)
run("Safe first departure", "20", "max")
run("Safe second departure", "max", "20")
run("Stationary train at the competing signal", "max", "0", reverse=True, nearby_second=True)
run("Uncontested maximum-speed departure", "max", None)
