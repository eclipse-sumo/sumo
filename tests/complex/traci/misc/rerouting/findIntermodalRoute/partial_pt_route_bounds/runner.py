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
# @author  Jakob Erdmann

import os
from pathlib import Path
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def stop_plan_and_rides():
    stops = [(stop.stoppingPlaceID, stop.until) for stop in traci.vehicle.getStops("partial")]
    rides = []
    for request_time in (2, 310):
        stages = traci.simulation.findIntermodalRoute(
            "NC", "CS", "public", depart=request_time,
            departPos=10, speed=0.1, destStop="A_down")
        rides.append((request_time, [(stage.intended, stage.depart, stage.destStop)
                                     for stage in stages if stage.type == traci.constants.STAGE_DRIVING]))
    return stops, rides


network = Path(__file__).resolve().parents[4] / "bugs" / "ticket4432" / "input_net.net.xml"
cmd = [sumolib.checkBinary("sumo"), "-n", str(network),
       "-a", "input_additional.add.xml", "--route-steps", "0", "--no-step-log"]
snapshot = "partial_pt_route.save.xml"
traci.start(cmd + ["-r", "input_routes.rou.xml"], numRetries=1)
try:
    traci.simulationStep()
    before = stop_plan_and_rides()
    print("bounded stop plan", before[0])
    for request_time, rides in before[1]:
        print("rides", request_time, rides)
    traci.simulation.saveState(snapshot)
finally:
    traci.close()

traci.start(cmd + ["--load-state", snapshot], numRetries=1)
try:
    after = stop_plan_and_rides()
    assert after == before, (before, after)
finally:
    traci.close()
