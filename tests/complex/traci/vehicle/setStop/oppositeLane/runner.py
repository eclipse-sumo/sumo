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
import sys
from collections import Counter

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


network = os.path.join(os.environ["SUMO_HOME"], "tests", "sumo", "opposite_direction_driving", "stop_opposite",
                       "net.net.xml")
traci.start([sumolib.checkBinary("sumo"), "--net-file", network, "--route-files", "input_routes.rou.xml",
             "--no-step-log"] + sys.argv[1:])
try:
    traci.simulationStep()
    traci.vehicle.setStop("ego", "a", 60, laneIndex=1, duration=99)
    traci.vehicle.setStop("ego", "a", 60, laneIndex=1, duration=0)
    traci.vehicle.setStop("ego", "a", 80, laneIndex=1, duration=3)
    traci.vehicle.setStop("ego", "a", 80, laneIndex=1, duration=6)
    traci.vehicle.setStop("ego", "a", 35, duration=2)
    traci.vehicle.setRoute("ego", ["a"])
    traci.simulation.saveState("checkpoint.xml")
    traci.simulation.loadState("checkpoint.xml")
    print("Route:", traci.vehicle.getRoute("ego"))
    print("Upcoming stops:", [(s.lane, s.endPos, s.duration) for s in traci.vehicle.getStops("ego")])

    stopped_lanes = Counter()
    while traci.simulation.getMinExpectedNumber():
        traci.simulationStep()
        if "ego" in traci.vehicle.getIDList() and traci.vehicle.isStopped("ego"):
            stopped_lanes[traci.vehicle.getLaneID("ego")] += 1
    print("Stopped steps by lane:", sorted(stopped_lanes.items()))
except traci.TraCIException as error:
    print(error)
finally:
    traci.close()
