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
scenario = test_home / "sumo" / "meso" / "jam_resolution_shortEdge"
checkpoint_time = 200
common = [sumolib.checkBinary("sumo"), "--mesosim", "--no-internal-links",
          "--net-file", str(scenario / "noInternal" / "net.net.xml"),
          "--default.speeddev", "0", "--default.departspeed", "0", "--seed", "2342",
          "--time-to-teleport", "-1", "--end", "250", "--precision", "4",
          "--no-step-log", "--no-duration-log", "--vehroute-output.write-unfinished"]


def departures(route_output):
    return {vehicle.get("id"): vehicle.get("depart") for vehicle in ET.parse(route_output).getroot()
            if float(vehicle.get("depart")) >= checkpoint_time}


subprocess.run(common + ["--route-files", str(scenario / "input_routes.rou.xml"),
                         "--vehroute-output", "continuous.rou.xml",
                         "--save-state.times", str(checkpoint_time), "--save-state.files", "checkpoint.xml",
                         "--save-state.precision", "16", "--save-state.rng"],
               stdout=subprocess.DEVNULL, check=True)
subprocess.run(common + ["--load-state", "checkpoint.xml", "--vehroute-output", "resumed.rou.xml"],
               stdout=subprocess.DEVNULL, check=True)
continuous = departures("continuous.rou.xml")
resumed = departures("resumed.rou.xml")
assert continuous
assert continuous == resumed, "Departure times changed after loading queue state."
print("Vehicle departures match after resuming the congested queue.")
