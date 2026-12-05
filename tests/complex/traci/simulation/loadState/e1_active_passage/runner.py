#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MoBility; see https://eclipse.dev/sumo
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
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def observations(detector):
    data = traci.inductionloop.getVehicleData(detector)
    return [(vehicle, round(entry, 6), round(leave, 6)) for vehicle, _, entry, leave, _ in data]


if "--mesosim" in sys.argv:
    print("Skipping microscopic induction loop passage checks in meso")
    sys.exit()

net = os.path.join(os.environ["SUMO_HOME"], "tests", "complex", "state", "net.net.xml")
cmd = [sumolib.checkBinary("sumo"), "-n", net, "-a", "input_additional.add.xml",
       "-r", "input_routes.rou.xml", "--no-step-log", "--save-state.precision", "9"] + sys.argv[1:]
for detector, checkpoint, completion in [("point", 4, 8), ("area", 8, 16), ("at_exit", 32, 35)]:
    traci.start(cmd)
    traci.simulationStep(checkpoint)
    print(detector, traci.vehicle.getLaneID("v"), checkpoint)
    print("Checkpoint", observations(detector))
    traci.simulation.saveState("checkpoint.xml")
    traci.simulationStep(completion)
    print("Uninterrupted completion", observations(detector))
    traci.simulation.loadState("checkpoint.xml")
    print("Quick reload", observations(detector))
    traci.simulationStep(completion)
    print("Quick completion", observations(detector))
    traci.close()

    traci.start(cmd + ["--load-state", "checkpoint.xml"])
    print("Startup reload", observations(detector))
    traci.simulationStep(completion)
    print("Startup completion", observations(detector))
    traci.close()
