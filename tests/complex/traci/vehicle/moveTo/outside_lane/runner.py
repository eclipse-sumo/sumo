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
# @date    2026-12-25


from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary("sumo"),
             '-n', 'input_net2.net.xml',
             '-r', 'input_routes.rou.xml',
             '--no-step-log', '-S', '-Q'] + sys.argv[1:])


def report(vehID):
    if vehID not in traci.vehicle.getIDList():
        print("  not on the road")
        return False
    print("  lane=%s pos=%.2f routeIndex=%s distance=%.2f" % (traci.vehicle.getLaneID(vehID),
                                                              traci.vehicle.getLanePosition(vehID),
                                                              traci.vehicle.getRouteIndex(vehID),
                                                              traci.vehicle.getDistance(vehID)))
    return True


def check(routeID, *moves, depart="now", actionStepLength=None, stop=None, sameStep=False):
    """insert a vehicle at WC_1, apply the given moveTo calls and report the result of each"""
    vehID = "v%s" % check.count
    check.count += 1
    traci.vehicle.add(vehID, routeID, depart=depart, departLane="1", departPos="50", departSpeed="0")
    if depart == "now":
        traci.simulationStep()
        if actionStepLength is None:
            traci.vehicle.setSpeed(vehID, 0)
        else:
            # call moveTo between two action steps of a moving vehicle
            traci.vehicle.setActionStepLength(vehID, actionStepLength)
            traci.simulationStep()
    if stop is not None:
        edgeID, stopPos, laneIndex = stop
        traci.vehicle.setStop(vehID, edgeID, stopPos, laneIndex)
    print(vehID, routeID)
    for laneID, pos in moves:
        print(" moveTo %s %.2f" % (laneID, pos))
        try:
            traci.vehicle.moveTo(vehID, laneID, pos)
        except traci.TraCIException as e:
            print("  %s" % e)
        if not sameStep or (laneID, pos) == moves[-1]:
            traci.simulationStep()
        if not report(vehID):
            return
        if not sameStep:
            traci.vehicle.setSpeed(vehID, 0)
    traci.vehicle.remove(vehID)


check.count = 0
length = traci.lane.getLength("WC_1")
lap = sum([traci.lane.getLength(lane) for lane in (
    "WC_1", ":C_16_1", "CE_1", ":E_0_0", "EC_1", ":C_6_1", "CW_1", ":W_0_0")])

# the boundaries of the lane are valid positions
check("turn", ("WC_1", length))
check("turn", ("CN_1", 0))
# beyond the end of the current lane: internal lanes (with internal junction) and the next edge
check("turn", ("WC_1", length + 5))
check("turn", ("WC_1", length + 10))
check("turn", ("WC_1", length + 30))
check("turn", (":C_18_0", 10))
# behind the start of a lane
check("turn", ("CN_1", 0), ("CN_1", -5))
check("turn", ("CN_1", 0), ("CN_1", -20))
check("turn", (":C_26_0", -2))
# the route or the lane connections end first
check("turn", ("WC_1", -1))
check("turn", ("CN_1", 100))
check("turn", ("WC_0", 100))
check("turn", ("CN_0", -5))
# a route which uses edge WC twice
check("loop", ("WC_1", 50 + lap))
check("loop", ("CW_1", length + 20), ("WC_1", -20))
# vehicle which is not yet inserted
check("turn", ("WC_1", length + 30), depart="1000")
# vehicle with a longer action step length
check("turn", ("WC_1", length + 30), actionStepLength=5)
check("loop", ("EC_1", -0.5), actionStepLength=5)
check("loop", ("CE_1", length + 30), actionStepLength=5)
# a stop between the old and the new position is skipped (on the lane, a parallel lane and a later edge)
check("turn", ("WC_1", length + 30), stop=("WC", 80, 1))
check("turn", ("WC_1", length + 30), stop=("WC", 80, 0))
check("loop", ("WC_1", length + 130), stop=("CE", 40, 0))
check("loop", ("CE_1", length + 30), stop=("CE", 40, 0))
# a stop at the end of the lane is kept despite rounding errors of the position
check("turn", ("WC_1", length + 1e-6), stop=("WC", length, 1))
# the vehicle changes to the lane of its stop if it moves back before the stop in the same step
check("turn", ("WC_1", length + 30), ("WC_1", 20), actionStepLength=1, stop=("WC", 80, 0), sameStep=True)
check("loop", ("WC_1", length + 30), ("CE_1", -60), actionStepLength=1, stop=("WC", 80, 0), sameStep=True)

traci.close()
