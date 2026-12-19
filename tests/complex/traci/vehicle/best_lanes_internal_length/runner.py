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
# @date    2026-12-01

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def get_distances(net, route):
    net = os.path.join(os.path.dirname(__file__), net)
    traci.start([sumolib.checkBinary("sumo"), "-n", net, "--step-length", "0.2",
                 "--no-step-log", "--no-duration-log"])
    distances = {}
    try:
        traci.route.add("route", route)
        traci.vehicle.add("ego", "route", departLane="0", departSpeed="10")
        while traci.simulation.getMinExpectedNumber() > 0:
            traci.simulationStep()
            if "ego" in traci.vehicle.getIDList():
                lane = traci.vehicle.getLaneID("ego")
                if lane not in distances:
                    distances[lane] = traci.vehicle.getBestLanes("ego")[0][1]
    finally:
        traci.close()
    return " ".join("%s=%.2f" % (lane, length) for lane, length in distances.items())


print("Split lane distances:", get_distances("net.net.xml", ["E0", "E1"]))
print("Unsplit lane distance:", get_distances("net2.net.xml", ["E0"]))
