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

# @file    runner.py
# @author  OpenAI Codex
# @date    2026-12-04

import os
import subprocess
import sys
from xml.etree import ElementTree

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa


command = [sumolib.checkBinary("sumo"), "-n", "net.net.xml", "--no-step-log", "--no-duration-log",
           "--pedestrian.striping.dawdling", "0"] + sys.argv[1:]
subprocess.check_call(command + ["-r", "input_routes.rou.xml", "--save-state.transportables",
                                 "--save-state.times", "100", "--save-state.files", "ride-state.xml",
                                 "--tripinfo-output", "uninterrupted.xml"])
subprocess.check_call(command + ["--load-state", "ride-state.xml", "--tripinfo-output", "resumed.xml"])

print("Saved ride arrival position", ElementTree.parse("ride-state.xml").find(".//ride").get("arrivalPos"))
walk_arrivals = []
for simulation in ("uninterrupted", "resumed"):
    person = ElementTree.parse(simulation + ".xml").find("personinfo")
    ride = person.find("ride")
    walk = person.find("walk")
    print(simulation, "ride arrival position", ride.get("arrivalPos"),
          "walk departure position", walk.get("departPos"), "walk length", walk.get("routeLength"))
    walk_arrivals.append(walk.get("arrival"))
print("Same walking arrival time", walk_arrivals[0] == walk_arrivals[1])
