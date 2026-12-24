#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
# @date    2026-12-24

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "--no-step-log"] + sys.argv[1:])

p = "p0"
traci.person.add(p, "SC", pos=50)
traci.person.appendWalkingStage(p, ["SC", "CN"], arrivalPos=50)
traci.simulationStep()
# from the road onto the junction and to the road behind it, then walk on
for y in (-10, 0, 10, 11):
    traci.person.moveToXY(p, "", 1.6, y, keepRoute=2)
    traci.simulationStep()
    print("y=%s road=%s lane=%s" % (y, traci.person.getRoadID(p), traci.person.getLaneID(p)))
    sys.stdout.flush()
while p in traci.person.getIDList():
    traci.simulationStep()
print("arrived at %s" % traci.simulation.getTime())
traci.close()
