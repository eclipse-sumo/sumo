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
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def occupants(label):
    print(label)
    for detector in traci.multientryexit.getIDList():
        ids = traci.multientryexit.getLastStepVehicleIDs(detector)
        speed = traci.multientryexit.getLastStepMeanSpeed(detector)
        print(detector, ids, f"{speed:.2f}")


def completions(label, filename, intervalIndex):
    print(label)
    intervals = ET.parse(filename).findall("interval")
    byDetector = {}
    for interval in intervals:
        byDetector.setdefault(interval.get("id"), []).append(interval)
    for detector, samples in sorted(byDetector.items()):
        interval = samples[intervalIndex]
        print(detector, interval.get("vehicleSum"), interval.get("meanTravelTime"),
              interval.get("meanOverlapTravelTime"), interval.get("meanSpeed"))


# The test network belongs to the checkout, including when SUMO runs from a wheel.
net = str(Path(__file__).resolve().parents[4] / "state" / "net.net.xml")
cmd = [sumolib.checkBinary("sumo"), "-n", net, "-r", "input_routes.rou.xml", "-a", "input_additional.add.xml",
       "--no-step-log", "--save-state.precision", "9"] + sys.argv[1:]
traci.start(cmd + ["--output-prefix", "quick-"])
traci.simulationStep(34)
print("Checkpoint", traci.vehicle.getLaneID("v"), f"{traci.vehicle.getLanePosition('v'):.2f}")
occupants("Before checkpoint")
traci.simulation.saveState("checkpoint.xml")
traci.simulationStep(55)
traci.simulation.loadState("quick-checkpoint.xml")
occupants("After quick reload")
traci.simulationStep(56)
traci.close()
completions("Uninterrupted passage", "quick-e3.xml", 0)
completions("Quick replay completed", "quick-e3.xml", -1)

traci.start(cmd + ["--load-state", "quick-checkpoint.xml", "--output-prefix", "startup-"])
occupants("After startup reload")
traci.simulationStep(56)
traci.close()
completions("Startup replay completed", "startup-e3.xml", -1)

traci.start(cmd + ["--load-state", "quick-checkpoint.xml", "--output-prefix", "remove-"])
traci.vehicle.remove("v")
traci.simulationStep()
occupants("After removing the restored vehicle")
traci.close()
