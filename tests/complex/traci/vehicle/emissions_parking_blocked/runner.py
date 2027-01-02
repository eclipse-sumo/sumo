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
# @date    2026-12-25

from __future__ import print_function
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary('sumo'),
             "-n", "input_net.net.xml",
             "-r", "input_routes.rou.xml",
             "--no-step-log",
             ] + sys.argv[1:])

# the first emission query of a vehicle initializes its engine state
queried = []
while traci.simulation.getTime() < 34:
    traci.simulationStep()
    time = traci.simulation.getTime()
    if time == 18:
        queried.append("queriedParked")
    if time == 23:
        queried.append("queriedBlocked")
    if "queriedReentering" in traci.simulation.getParkingEndingVehiclesIDList():
        queried.append("queriedReentering")
    for vehID in queried:
        print(time, vehID, "speed=%.2f CO2=%.2f" % (
            traci.vehicle.getSpeed(vehID), traci.vehicle.getCO2Emission(vehID)))
traci.close()
