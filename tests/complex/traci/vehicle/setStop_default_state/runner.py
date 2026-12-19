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

# @file    runner.py
# @author  Mirko Barthauer (Technische Universitaet Braunschweig)
# @date    2018-09-27

from __future__ import print_function
import os
import sys
import xml.etree.ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa
import traci.constants as tc  # noqa

sumoBinary = sumolib.checkBinary('sumo')
traci.start([sumoBinary,
             "-n", "input_net4.net.xml",
             "-r", "input_routes.rou.xml",
             "--stop-output", "stopinfos.xml",
             "--xml-validation", "always",
             "--no-step-log",
             ] + sys.argv[1:])


vehID = "v"
traci.simulationStep()
traci.vehicle.setStop(vehID, "B1C1")
traci.simulation.saveState("state.xml")
# Releases through 1.29 wrote this duration as decimal seconds.
legacy = ET.parse("state.xml")
stop = legacy.find(".//vehicle/stop")
assert stop.get("duration") == "max"
stop.set("duration", "9223372036854774.807")
legacy.write("legacy.xml", encoding="utf-8")
traci.simulation.loadState("legacy.xml")
while traci.simulation.getTime() < 100:
    traci.simulationStep()
traci.simulation.saveState("state2.xml")
traci.simulation.loadState("state2.xml")
traci.simulation.saveState("reloaded.xml")
assert ET.parse("reloaded.xml").find(".//vehicle/stop").get("duration") == "max"

traci.close()
