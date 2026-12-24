#!/usr/bin/env python
# -*- coding: utf-8 -*-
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
# @author  dubsector
# @date    2026-12-15

"""assigning a person its own vehicle specific type must not delete that type"""

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"), "-c", "sumo.sumocfg"] + sys.argv[1:])
traci.person.add("p", "2fi", 10)
traci.person.appendWalkingStage("p", ["2fi", "2si"], 20)
traci.simulationStep()
traci.person.setSpeed("p", 1)
singular = traci.person.getTypeID("p")
print("type", singular, "speed", traci.person.getMaxSpeed("p"))
traci.person.setType("p", singular)
print("type", traci.person.getTypeID("p"), "speed", traci.person.getMaxSpeed("p"))
traci.person.setSpeed("p", 1.2)
print("type", traci.person.getTypeID("p"), "speed", traci.person.getMaxSpeed("p"))
while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()
print("simulation ended at", traci.simulation.getTime())
traci.close()
