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
# @date    2026-12-21

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


def sample(loop):
    values = []
    for _ in range(5):
        values.append((round(traci.vehicle.getLanePosition("vehicle"), 2),
                       round(traci.inductionloop.getTimeSinceDetection(loop), 3)))
        traci.simulationStep()
    return values


args = ["-c", "sumo.sumocfg", "--meso-interpolate-pos", "--meso-edgelength", "10",
        "--step-length", "0.1", "--no-step-log", "--no-duration-log"]
traci.start([sumolib.checkBinary("sumo"), *args, *sys.argv[1:]])
try:
    loop, = (detector for detector in traci.inductionloop.getIDList()
             if traci.inductionloop.getLaneID(detector) == "A0B0_0")
    print("detector", round(traci.inductionloop.getPosition(loop), 2))
    traci.simulationStep(2.6)
    traci.simulation.saveState("detector.state.xml")
    print("before loading state", sample(loop))
    traci.load([*args, "--load-state", "detector.state.xml"])
    print("after loading state", sample(loop))

    traci.load(args)
    traci.simulationStep(2.5)
    traci.vehicle.remove("vehicle", traci.constants.REMOVE_VAPORIZED)
    traci.simulationStep()
    # The socket and in-process commands can remove the vehicle one tick apart.
    gap = round(traci.inductionloop.getTimeSinceDetection(loop), 3)
    print("cleared within one step after removal", 0. <= gap <= traci.simulation.getDeltaT())

    traci.load(args)
    traci.simulationStep(2.6)
    traci.vehicle.setLength("vehicle", 1.)
    traci.simulationStep()
    print("after shortening", round(traci.inductionloop.getTimeSinceDetection(loop), 3))

    traci.load(args)
    traci.simulationStep(2.5)
    traci.vehicle.setLength("vehicle", 8.)
    traci.simulationStep(2.9)
    print("long vehicle before segment exit", round(traci.inductionloop.getTimeSinceDetection(loop), 3))
    traci.simulationStep(3.1)
    print("long vehicle after segment exit", round(traci.inductionloop.getTimeSinceDetection(loop), 3))
finally:
    traci.close()
