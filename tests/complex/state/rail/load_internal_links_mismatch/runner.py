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

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-04

import os
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
import sumolib  # noqa


if "--mesosim" in sys.argv:
    print("Skipping microscopic link topology checks in meso")
    sys.exit()

source = sumo_home / "tests" / "complex" / "state" / "rail" / "save_rail_signal_approach_steplength"
cmd = [sumolib.checkBinary("sumo"), "-n", str(source / "net.net.xml"), "--no-step-log", "--end", "8"]
demand = ["-r", str(source / "input_routes.rou.xml"), "--default.speeddev", "0"]
direct = ["--no-internal-links"]


def load(state, enabled_options, expected_code):
    result = subprocess.run(cmd + ["--load-state", state] + enabled_options, capture_output=True, text=True)
    assert result.returncode == expected_code, (result.stdout, result.stderr)
    for message in result.stderr.splitlines():
        if message.startswith("Error:"):
            print(message)


for name, save_options, mismatched_options in (("direct", direct, []), ("internal", [], direct)):
    state = name + ".xml"
    subprocess.run(cmd + demand + save_options + ["--save-state.times", "6", "--save-state.files", state],
                   capture_output=True, check=True)
    print("Matching", name, "links")
    load(state, save_options, 0)
    print("Mismatched", name, "links")
    load(state, mismatched_options, 1)

print("Missing link with matching topology")
state = ElementTree.parse("direct.xml")
state.find(".//link").set("to", "missing_0")
state.write("missing.xml")
load("missing.xml", direct, 1)
