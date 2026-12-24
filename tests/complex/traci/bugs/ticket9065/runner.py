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
# @date    2026-12-14

from __future__ import absolute_import
from __future__ import print_function

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


extra = list(sys.argv[1:])
if "--mesosim" not in extra:
    extra.append("--mesosim")
if "--meso-junction-control" not in extra:
    extra.append("--meso-junction-control")

traci.start([
    sumolib.checkBinary("sumo"),
    "--no-step-log",
    "--no-duration-log",
    "-n", "net.net.xml",
    "-r", "input_routes.rou.xml",
    "--default.speeddev", "0",
    "--tripinfo-output", "tripinfo.xml",
] + extra)

check_times = {2.0, 10.0, 15.0, 22.0, 35.0, 50.0, 62.0, 75.0, 92.0}
while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()
    t = traci.simulation.getTime()
    if t in check_times:
        for veh_id in sorted(traci.vehicle.getIDList()):
            print("t=%.1f veh=%s edge=%s timeLoss=%.2f" % (
                t, veh_id, traci.vehicle.getRoadID(veh_id), traci.vehicle.getTimeLoss(veh_id)))

traci.close()
