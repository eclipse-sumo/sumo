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
# @author  Mark Colley
# @date    2026-12-01

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib
import traci

for memory in ("0", "1"):
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml",
                 "--no-step-log", "--duration-log.disable",
                 "--waiting-time-memory", memory])
    traci.route.add("route", ["2fi", "2si"])
    traci.vehicle.add("horiz", "route")
    traci.simulationStep()
    traci.vehicle.setSpeed("horiz", 0)
    print("memory", memory)
    for _ in range(3):
        traci.simulationStep()
        print(traci.vehicle.getWaitingTime("horiz"), traci.vehicle.getAccumulatedWaitingTime("horiz"))
    traci.close()
