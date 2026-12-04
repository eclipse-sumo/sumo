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
from xml.etree import ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa

base = [sumolib.checkBinary("sumo"), "-n", "net.net.xml", "--end", "11", "--save-state.times", "10",
        "--save-state.rng", "--thread-rngs", "2", "--no-step-log", "--no-duration-log"]
subprocess.run(base + ["-r", "input_routes.rou.xml", "--save-state.files", "saved.xml"], check=True)
tree = ET.parse("saved.xml")
saved = tree.find("rngState")
tree.getroot().remove(saved)
tree.write("without-rng.xml")


def snapshot(input_file, options):
    subprocess.run(base + ["--load-state", input_file, "--save-state.files", "result.xml"] + options, check=True)
    state = ET.parse("result.xml").find("rngState")
    return state.attrib, [lane.attrib for lane in state.findall("rngLane")]


restored = snapshot("saved.xml", [])
fresh = snapshot("without-rng.xml", [])
assert restored == (saved.attrib, [lane.attrib for lane in saved.findall("rngLane")])
assert restored[0] != fresh[0] and restored[1] != fresh[1]
assert snapshot("saved.xml", ["--random", "false"]) == restored
for options in (["--seed", "42"], ["--seed", "23423"], ["--random"]):
    assert snapshot("saved.xml", options) == snapshot("without-rng.xml", options), options
print("Default loading restores global and lane RNG states. Explicit seed and random use fresh streams.")
