#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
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

import os
from pathlib import Path
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def observations(detectors):
    return [(detector, traci.lanearea.getLastStepVehicleIDs(detector),
             round(traci.lanearea.getLastStepOccupancy(detector), 4),
             traci.lanearea.getLastStepMeanSpeed(detector),
             traci.lanearea.getJamLengthVehicle(detector))
            for detector in detectors]


# The test network belongs to the checkout, including when SUMO runs from a wheel.
net = str(Path(__file__).resolve().parents[4] / "state" / "net.net.xml")
cmd = [sumolib.checkBinary("sumo"), "-n", net, "-a", "input_additional.add.xml", "-r", "input_routes.rou.xml",
       "--no-step-log", "--save-state.precision", "9"] + sys.argv[1:]
for time, detectors in ((34, ["single", "multiple"]), (52, ["stop"])):
    traci.start(cmd)
    traci.simulationStep(time)
    print(f"Checkpoint at {time}", observations(detectors))
    traci.simulation.saveState("checkpoint.xml")
    traci.simulationStep()
    print("Uninterrupted next step", observations(detectors))
    traci.simulationStep(time + 7)
    traci.simulation.loadState("checkpoint.xml")
    print("Quick reload", observations(detectors))
    traci.simulationStep()
    print("Quick next step", observations(detectors))
    traci.close()

    traci.start(cmd + ["--load-state", "checkpoint.xml"])
    print("Startup reload", observations(detectors))
    traci.simulationStep()
    print("Startup next step", observations(detectors))
    traci.close()
