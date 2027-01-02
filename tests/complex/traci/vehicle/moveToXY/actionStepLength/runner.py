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
# @date    2026-12-25

# moveToXY calls which are less frequent than the simulation steps (#8652)
from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

TS = 0.1
PERIOD = 5

traci.start([sumolib.checkBinary("sumo"), '-n', 'input_net2.net.xml',
             '--no-step-log', '--step-length', str(TS)] + sys.argv[1:])
traci.route.add("r0", ["SC", "CN"])
traci.route.add("r1", ["EC", "CW"])
traci.vehicle.add("v0", "r0", departPos="74", departSpeed="5")
traci.vehicle.add("v1", "r1", departSpeed="10")
traci.simulationStep()
for vehID in ["v0", "v1"]:
    traci.vehicle.setActionStepLength(vehID, PERIOD * TS)
x, y = traci.vehicle.getPosition("v0")
speed = 5
for step in range(1, 51):
    # the external positions move at 5 m/s, brake with 4 m/s^2 and continue at 3 m/s
    if 25 < step <= 30:
        speed -= 4 * TS
    y += speed * TS
    call = step % PERIOD == 0 and step <= 40
    if call:
        traci.vehicle.moveToXY("v0", "", -1, x, y)
    if step == 20:
        # a single call to another lane, the vehicle must brake for the red light
        traci.vehicle.moveToXY("v1", "EC", 1, 140, 101.6)
    traci.simulationStep()
    print("step=%s call=%s speed=%.2f deviation=%.2f lane=%s v1Speed=%.2f v1Lane=%s" % (
        step, call, traci.vehicle.getSpeed("v0"),
        traci.vehicle.getPosition("v0")[1] - y, traci.vehicle.getLaneID("v0"),
        traci.vehicle.getSpeed("v1"), traci.vehicle.getLaneID("v1")))
traci.close()
