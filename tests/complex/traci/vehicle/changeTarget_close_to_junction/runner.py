#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.org/sumo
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
# @author  Eclipse SUMO contributors
# @date    2026-12-14

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


def try_change_target(veh_id, target):
    try:
        traci.vehicle.changeTarget(veh_id, target)
        print("%s -> %s: OK route=%s" % (veh_id, target, traci.vehicle.getRoute(veh_id)))
    except traci.TraCIException:
        print("%s -> %s: FAILED route=%s" % (veh_id, target, traci.vehicle.getRoute(veh_id)))


sumoBinary = sumolib.checkBinary("sumo")
traci.start([
    sumoBinary,
    "-n", "net.net.xml",
    "-r", "input_routes.rou.xml",
    "--vehroute-output", "vehroutes.xml",
    "--no-step-log",
] + sys.argv[1:])

actions = {
    1: [
        ("v1", "right_dead"),
        ("v7", "l2"),
        ("v10", "l4"),
        ("v10", "r4"),
    ],
    4: [("v8", "r3")],
    11: [("v2", "target")],
    14: [("v9", "l3")],
    21: [("v3", "left_dead")],
    31: [("v4", "right_dead")],
    41: [("v5", "target")],
    51: [("v6", "right_dead")],
}

step = 0
while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()
    step += 1
    for veh_id, target in actions.get(step, []):
        try_change_target(veh_id, target)

traci.close()
