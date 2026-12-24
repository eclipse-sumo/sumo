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
# @date    2026-12-24

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa


def run(speedMode):
    """return (speed, speedWithoutTraCI) for every vehicle and step"""
    result = {}
    traci.start([sumolib.checkBinary("sumo"),
                 "-n", "input_net.net.xml",
                 "-r", "input_routes.rou.xml",
                 "--no-step-log",
                 "--step-length", "0.5"] + sys.argv[1:])
    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
        for vehID in traci.simulation.getDepartedIDList():
            traci.vehicle.setSpeedMode(vehID, speedMode)
        for vehID in traci.vehicle.getIDList():
            result[traci.simulation.getTime(), vehID] = (traci.vehicle.getSpeed(vehID),
                                                         traci.vehicle.getSpeedWithoutTraCI(vehID))
    traci.close()
    return result


# without a speed command, ignoring the maximum deceleration (bit 2 = 0 -> speedMode 27)
# activates the computation of the uninfluenced speed but must not change any speed
default = run(31)
influenced = run(27)
print("same vehicle steps: %s" % (sorted(default) == sorted(influenced)))
print("changed speeds: %s" % sum([default[k][0] != influenced[k][0] for k in default if k in influenced]))
print("speeds different from getSpeedWithoutTraCI: %s" % sum([v != vOrig for v, vOrig in influenced.values()]))
