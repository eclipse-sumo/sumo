#!/usr/bin/env python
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
# @date    2026-12-13


import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa: E402
import traci  # noqa: E402


def check_movement(label, time_step, mean_speed, start_speed=None, speed=None):
    if start_speed is not None:
        traci.vehicle.setPreviousSpeed("ego", start_speed)
    if speed is not None:
        traci.vehicle.setSpeed("ego", speed)
    x, y = traci.vehicle.getPosition("ego")
    traci.vehicle.moveToXY(
        "ego", "", -1, x + mean_speed * time_step, y, keepRoute=2, matchThreshold=0.05
    )
    traci.simulationStep()
    actual_x, actual_y = traci.vehicle.getPosition("ego")
    assert (
        abs(actual_x - (x + mean_speed * time_step)) < 1e-6 and abs(actual_y - y) < 1e-6
    )
    print(
        f"{label}: speed={traci.vehicle.getSpeed('ego'):.2f}, "
        f"acceleration={traci.vehicle.getAcceleration('ego'):.2f}"
    )


for ballistic, time_step in ((False, 1), (True, 1), (True, 0.25)):
    traci.start(
        [
            sumolib.checkBinary("sumo"),
            "-n",
            "input_net.net.xml",
            "--no-step-log",
            "--step-method.ballistic",
            str(ballistic).lower(),
            "--step-length",
            str(time_step),
        ]
    )
    try:
        traci.route.add("straight", ["beg"])
        traci.vehicle.add("ego", "straight", departPos="20", departSpeed="4")
        traci.simulationStep()
        traci.vehicle.setSpeedMode("ego", 0)
        print(f"Ballistic={ballistic}, step={time_step} s")
        check_movement("Accelerate", time_step, 4.5)
        check_movement("Decelerate", time_step, 4.5, start_speed=5)
        check_movement("Stop during step", time_step, 0.25, start_speed=1)
        check_movement("Stationary", time_step, 0, start_speed=0.5)
        check_movement("Explicit speed", time_step, 4.5, start_speed=4, speed=4.75)
        x, y = traci.vehicle.getPosition("ego")
        traci.vehicle.moveToXY(
            "ego", "", -1, x, y + 1, keepRoute=2, matchThreshold=0.05
        )
        traci.simulationStep()
        assert traci.vehicle.getLaneID("ego") == ""
        check_movement("Off-road", time_step, 4.5, start_speed=4, speed=-1)
    finally:
        traci.close()
