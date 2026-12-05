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
# @date    2026-12-04

from pathlib import Path
import os
import sys

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
import sumolib  # noqa
import traci  # noqa


def speed_gain(variation):
    network = Path(__file__).resolve().parents[4] / "sumo/sublane_model/speedGain/net.net.xml"
    traci.start([
        sumolib.checkBinary("sumo"), "-n", str(network), "-r", "input_routes.rou.xml",
        "--step-length", "0.1", "--no-step-log",
    ] + sys.argv[1:])
    try:
        for lane in ("beg_0", "beg_1"):
            traci.lane.setMaxSpeed(lane, 30)
        traci.simulationStep()
        for vehicle in ("ego", "lead"):
            traci.vehicle.setSpeedMode(vehicle, 0)
            traci.vehicle.setLaneChangeMode(vehicle, 0)
            traci.vehicle.setSpeed(vehicle, 10)
        traci.simulationStep()
        values = []
        for step in range(120):
            traci.vehicle.setSpeed("lead", 10 + variation * (step % 2))
            traci.simulationStep()
            values.append(float(traci.vehicle.getParameter("ego", "laneChangeModel.speedGainProbabilityLeft")))
        assert traci.vehicle.getLaneID("ego") == "beg_0"
        return values
    finally:
        traci.close()


constant = speed_gain(0)
alternating = speed_gain(0.001)
assert constant[-1] > 2.5, constant
assert all(after >= before for before, after in zip(alternating, alternating[1:])), alternating
assert abs(constant[-1] - alternating[-1]) < 0.05, (constant[-1], alternating[-1])
print("Speed-gain motivation keeps growing with a stable speed advantage")
