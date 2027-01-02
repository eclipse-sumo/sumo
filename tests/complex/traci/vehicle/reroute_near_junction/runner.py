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
# @date    2026-12-12

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa

for name, network, lane, remaining in [
        ("near", "net.net.xml", 0, 15),
        ("far", "net.net.xml", 0, 180),
        ("unreachable", "net.net.xml", 1, 15),
        ("slow exit", "net.net.xml", 0, 15),
        ("internal", "input_net2.net.xml", 0, 15),
]:
    traci.start([sumolib.checkBinary("sumo"), "-n", network, "-r", "input_routes.rou.xml",
                 "--no-step-log", "--no-duration-log"])
    length = traci.lane.getLength("approach_%s" % lane)
    traci.vehicle.add("ego", "long", typeID="motor", departLane=str(lane),
                      departPos=str(length - remaining), departSpeed="30")
    traci.simulationStep()
    if name == "slow exit":
        traci.lane.setMaxSpeed("short1_0", 5)
    traci.vehicle.setAdaptedTraveltime("ego", "short1", 1)
    traci.vehicle.rerouteTraveltime("ego", currentTravelTimes=False)
    print(name, traci.vehicle.getRoute("ego")[1])
    traci.close()
