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
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa: E402


def run(flags):
    network = Path(__file__).resolve().parents[1] / "insertionCapacity_2lane" / "input_net.net.xml"
    command = [
        sumolib.checkBinary("sumo"),
        "-n",
        str(network),
        "-r",
        "input_routes.rou.xml",
        "--tripinfo-output",
        "stdout",
        "--precision",
        "6",
        "--no-step-log",
    ]
    output = subprocess.run(command + list(flags) + sys.argv[1:], capture_output=True, check=True, timeout=60)
    trips = ET.fromstring(output.stdout).findall("tripinfo")
    assert len(trips) == 8
    return tuple(sorted((trip.get("id"), trip.get("speedFactor")) for trip in trips))


with ThreadPoolExecutor(max_workers=8) as pool:
    fixed = set(pool.map(run, [("--seed", "42")] * 3))
    randomized = set(pool.map(run, [("--random",)] * 8))
assert len(fixed) == 1, fixed
# Allow occasional random coincidences while detecting runs seeded from the same clock second.
assert len(randomized) >= 4, len(randomized)
print("Concurrent runs reproduce an explicit seed and vary with --random.")
