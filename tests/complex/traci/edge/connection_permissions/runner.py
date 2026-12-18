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
# @author  Jakob Erdmann
# @date    2026-12-16

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

for net, extra in (("net.net.xml", []), ("input_net.net.xml", ["--no-internal-links"])):
    traci.start([sumolib.checkBinary("sumo"), "-n", net, "-r", "input_routes.rou.xml", "-a", "input_additional.add.xml",
                 "--no-step-log"] + extra)

    def show_routes(label):
        for vtype in ("car", "bus", "truck"):
            route = traci.simulation.findRoute("start", "end", vType=vtype)
            print(net, label, vtype, " ".join(route.edges))

    show_routes("initial")
    traci.lane.setDisallowed("short_0", ["bus"])
    show_routes("bus_disallowed")
    traci.lane.setDisallowed("short_0", [])
    show_routes("reopened")
    traci.lane.setAllowed("start_0", ["passenger", "bus"])
    traci.lane.setDisallowed("start_0", [])
    show_routes("source_reopened")
    traci.vehicletype.copy("bus", "slow_bus")
    traci.vehicletype.setMaxSpeed("slow_bus", 1)
    traci.route.add("short_route", ["start", "short", "end"])
    traci.vehicle.add("vehicle", "short_route", typeID="slow_bus")
    traci.simulationStep(6)
    show_routes("temporary_closure")
    print(net, "closure_continuation", traci.vehicle.getBestLanes("vehicle")[0][4:])
    traci.simulationStep(11)
    show_routes("temporary_reopened")
    print(net, "reopened_continuation", traci.vehicle.getBestLanes("vehicle")[0][4:])
    traci.close()
