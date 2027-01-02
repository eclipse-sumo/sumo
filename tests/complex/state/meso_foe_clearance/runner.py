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

import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
import sumolib  # noqa


test_home = Path(os.environ.get("TEXTTEST_HOME", sumo_home / "tests"))
scenario = (test_home / "sumo" / "junction_model" / "approachInformation"
            / "symmetrical_left_turn_with_straight_followers2")
checkpoint_time = 8.9
common = [sumolib.checkBinary("sumo"), "--mesosim", "--meso-junction-control",
          "--net-file", str(scenario / "net2.net.xml"),
          "--route-files", str(scenario / "input_routes.rou.xml"),
          "--step-length", "0.1", "--end", "12", "--seed", "2342", "--precision", "4",
          "--no-step-log", "--no-duration-log", "--time-to-teleport", "20", "--collision.check-junctions"]


def approaches(link_output):
    return {
        timestep.get("id"): [(link.get("from"), link.get("to"), vehicle.attrib)
                             for link in timestep for vehicle in link]
        for timestep in ET.parse(link_output).getroot()
        if float(timestep.get("id")) >= checkpoint_time
    }


subprocess.run(common + ["--link-output", "continuous.xml", "--save-state.times", str(checkpoint_time),
                         "--save-state.files", "checkpoint.xml", "--save-state.rng"],
               stdout=subprocess.DEVNULL, check=True)
subprocess.run(common + ["--link-output", "reloaded.xml", "--load-state", "checkpoint.xml"],
               stdout=subprocess.DEVNULL, check=True)
continuous = approaches("continuous.xml")
reloaded = approaches("reloaded.xml")
assert continuous and any(continuous.values())
assert continuous.keys() == reloaded.keys()
for step in continuous:
    assert continuous[step] == reloaded[step], "Junction approaches changed at time " + step
print("Junction approaches match after resuming from the checkpoint.")
