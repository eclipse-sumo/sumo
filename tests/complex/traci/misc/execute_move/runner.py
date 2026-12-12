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
# @author  Jakob Erdmann
# @date    2015-02-06


from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa


def step():
    s = traci.simulation.getTime()
    traci.simulationStep()
    return s


def move():
    traci.executeMove()
    speed = traci.vehicle.getSpeed("veh0")
    print(speed)
    variable_speed = traci.vehicle.getSubscriptionResults("veh0")[traci.constants.VAR_SPEED]
    print("Variable subscription matches", variable_speed == speed)
    context = traci.vehicle.getContextSubscriptionResults("veh0")
    if "veh0" in context:
        print("Context subscription matches", context["veh0"][traci.constants.VAR_SPEED] == speed)
    else:
        print("Context subscription vehicles", sorted(context))


traci.start([sumolib.checkBinary('sumo'), "-c", "sumo.sumocfg"] + sys.argv[1:])
print("step", step())
traci.vehicle.subscribe("veh0", [traci.constants.VAR_SPEED])
traci.vehicle.subscribeContext("veh0", traci.constants.CMD_GET_VEHICLE_VARIABLE, 100, [traci.constants.VAR_SPEED])

print(traci.vehicle.getSpeed("veh0"))
move()
print("step", step())
print(traci.vehicle.getSpeed("veh0"))
move()
print("step", step())
print(traci.vehicle.getSpeed("veh0"))

traci.close()
