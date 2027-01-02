#!/usr/bin/env python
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
# @date    2026-12-02

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def parameter(vehicle, key):
    return float(traci.vehicle.getParameter(vehicle, "laneChangeModel." + key))


def observe(label, vehicle):
    print(label, traci.vehicle.getTypeID(vehicle),
          parameter(vehicle, "lcStrategic"), parameter(vehicle, "lcCooperative"), parameter(vehicle, "lcAssertive"))


def check_type_changes():
    traci.simulationStep()
    observe("Original", "manual")
    traci.vehicle.setParameter("manual", "laneChangeModel.lcStrategic", "7")
    traci.vehicle.setLength("manual", 5.2)
    assert parameter("manual", "lcStrategic") == 7

    traci.vehicle.setType("manual", "updated")
    observe("TraCI type", "manual")
    traci.vehicle.setType("manual", "original")
    observe("TraCI type restored", "manual")

    for _ in range(100):
        if traci.vehicle.getRoadID("calibrated") == "d1":
            break
        traci.simulationStep()
    else:
        raise AssertionError("Vehicle never reached calibrator")
    observe("Calibrated type", "calibrated")


for model, options in (("LC2013", []), ("SL2015", ["--lateral-resolution", "0.64"])):
    print(model)
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
                 "-a", "input_additional.add.xml", "--no-step-log"] + options)
    try:
        check_type_changes()
    finally:
        traci.close()
