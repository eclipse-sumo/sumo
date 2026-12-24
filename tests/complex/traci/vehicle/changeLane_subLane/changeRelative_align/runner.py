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
# @author  Josh
# @date    2026-12-15

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

sumoBinary = sumolib.checkBinary('sumo')
traci.start([sumoBinary,
             "-n", "input_net.net.xml",
             "-r", "input_routes.rou.xml",
             "--lateral-resolution", "0.8",
             "--step-length", "0.2",
             "--no-step-log",
             ] + sys.argv[1:])

vehicles = [
    ("v_default", "0", "0", "300", None),
    ("v_always", "350", "current", "max", 2645),
    ("v_never", "600", "current", "max", 597),
]
for vehID, departPos, arrivalLane, arrivalPos, lcMode in vehicles:
    traci.vehicle.add(vehID, "r0", departLane="0", departPos=departPos,
                      arrivalLane=arrivalLane, arrivalPos=arrivalPos)
    if lcMode is not None:
        traci.vehicle.setLaneChangeMode(vehID, lcMode)

for _ in range(5):
    traci.simulationStep()

for vehID, _, _, _, _ in vehicles:
    traci.vehicle.changeLaneRelative(vehID, 1, 10)

for _ in range(35):
    traci.simulationStep()
    t = traci.simulation.getTime()
    parts = []
    for vehID, _, _, _, _ in vehicles:
        lane = traci.vehicle.getLaneIndex(vehID)
        posLat = traci.vehicle.getLateralLanePosition(vehID)
        if abs(posLat) < 1e-4:
            posLat = 0.0
        parts.append("%s=(%d,%.2f)" % (vehID, lane, posLat))
    print("t=%.1f %s" % (t, " ".join(parts)))

traci.close()
