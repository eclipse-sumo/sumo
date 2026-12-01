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
# @date    2026-12-01

import subprocess
import sys

import sumolib
import traci


traci.start([sumolib.checkBinary("sumo"), "-n", sys.argv[1], "--lateral-resolution", "0.8",
             "--collision.action", "warn", "--collision.stoptime", "3", "--collision.mingap-factor", "0",
             "--default.speeddev", "0", "--no-step-log", "--no-duration-log"], stdout=subprocess.DEVNULL)
try:
    traci.route.add("r", ["beg"])
    traci.vehicletype.copy("DEFAULT_VEHTYPE", "long")
    traci.vehicletype.setLength("long", 20)

    colliding = ("a", "b", "long")
    filler = [(f"p{i}", 220 + i * 40) for i in range(6)]
    for vehicle, position in list(zip(colliding, (50, 100, 150))) + filler:
        traci.vehicle.add(vehicle, "r", typeID="long" if vehicle == "long" else "DEFAULT_VEHTYPE",
                          departLane="1" if vehicle in colliding else "0",
                          departPos=str(position), departSpeed="10")
        traci.vehicle.setLaneChangeMode(vehicle, 0)
    traci.simulationStep(2)
    assert len(traci.vehicle.getIDList()) == 9

    # The first collision moves b backward before the next pair is checked.
    for vehicle, position in zip(colliding, (100, 100, 107)):
        traci.vehicle.setSpeedMode(vehicle, 0)
        traci.vehicle.setSpeed(vehicle, 10)
        traci.vehicle.moveTo(vehicle, "beg_0", position)
    traci.simulationStep()
    for collision in traci.simulation.getCollisions():
        print(collision.collider, collision.victim)
finally:
    traci.close()
