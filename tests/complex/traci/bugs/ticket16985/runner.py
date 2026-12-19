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
# @date    2026-12-03

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa

base = [sumolib.checkBinary("sumo"), "--no-step-log", "--no-duration-log", "--time-to-teleport", "-1"]
meso = ["--mesosim", "--meso-lane-queue", "--meso-edgelength"]
for mode, net, routes, options, step in (
        ("micro", "input_net.net.xml", "input_routes.rou.xml", [], 1),
        ("meso", "input_net.net.xml", "input_routes.rou.xml", meso + ["50"], 1),
        ("meso_internal", "input_net2.net.xml", "input_routes.rou.xml", meso + ["10"], 0.25),
        ("meso_alternate_connector", "input_net4.net.xml", "input_routes3.rou.xml", meso + ["10"], 0.25),
        ("meso_fallback", "input_net3.net.xml", "input_routes2.rou.xml", meso + ["50"], 1)):
    traci.start(base + ["-n", net, "-r", routes, "--step-length", str(step)] + options)
    paths = {}
    for _ in range(int(140 / step)):
        traci.simulationStep()
        if mode == "meso_alternate_connector" and traci.simulation.getTime() == 1:
            traci.lane.setAllowed(":merge_2_0", ["truck"])
        for vehicle in traci.vehicle.getIDList():
            if mode in ("meso_internal", "meso_alternate_connector"):
                road = traci.vehicle.getSegmentID(vehicle).rsplit(":", 1)[0]
            else:
                road = traci.vehicle.getRoadID(vehicle)
            lane = "%s_%s" % (road, traci.vehicle.getLaneIndex(vehicle))
            path = paths.setdefault(vehicle, [])
            if not path or lane != path[-1]:
                path.append(lane)
    print(mode, "arrived", traci.simulation.getMinExpectedNumber() == 0)
    traci.close()
    for vehicle, path in sorted(paths.items()):
        print(mode, vehicle, " ".join(path))
