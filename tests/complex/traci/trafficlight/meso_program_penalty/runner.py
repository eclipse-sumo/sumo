#!/usr/bin/env python
# -*- coding: utf-8 -*-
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


import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

net = Path(os.environ["TEXTTEST_HOME"]) / "sumo/meso/bugs/ticket5723b/net.net.xml"
commands = [
    sumolib.checkBinary("sumo"), "-n", str(net), "-r", "input_routes.rou.xml",
    "-a", "input_additional.add.xml", "--mesosim", "--meso-junction-control", "false",
    "--meso-tls-penalty", "0.5", "--meso-tls-flow-penalty", "0",
    "--default.speeddev", "0", "--no-step-log", "--no-duration-log", "--no-warnings",
    "--tripinfo-output", "trips.xml",
]

for model, options in (("meso", []), ("meso-ltm", ["--meso-ltm"])):
    for case, program, arrival in (("inactive green", "0", 16),
                                   ("switch to green", "fast", 8),
                                   ("switch back to red", "0", 16),
                                   ("restore red", "0", 16)):
        traci.start(commands + options, stdout=subprocess.DEVNULL)
        try:
            assert traci.trafficlight.getProgram("C") == "0"
            if case in ("switch back to red", "restore red"):
                traci.trafficlight.setProgram("C", "fast")
            if case == "restore red":
                traci.trafficlight.setProgram("C", "0")
            traci.simulationStep(4)
            if case == "switch to green":
                traci.trafficlight.setProgram("C", "fast")
            elif case == "switch back to red":
                traci.trafficlight.setProgram("C", "0")
            elif case == "restore red":
                traci.simulation.saveState("restore.xml")
                traci.trafficlight.setProgram("C", "fast")
                traci.simulation.loadState("restore.xml")
            assert traci.trafficlight.getProgram("C") == program
            traci.simulationStep(25)
        finally:
            traci.close()
        observed = float(ET.parse("trips.xml").find("tripinfo").get("arrival"))
        print(model, case, observed)
        assert observed == arrival, (model, case, observed, arrival)
