#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
# @author  dubsector
# @date    2026-12-15

"""distances to positions far away from the network"""

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa



def distance(function, *args):
    try:
        return "%.2f" % function(*args)
    except traci.TraCIException as e:
        return "error (%s)" % e


traci.start([sumolib.checkBinary("sumo"), "-c", "sumo.sumocfg"] + sys.argv[1:])
traci.person.add("p", "2fi", 10)
traci.person.appendWalkingStage("p", ["2fi", "2si"], 20)
for step in range(3):
    traci.simulationStep()
for x, y in ((0, 0), (1e9, 122), (-1e9, 2), (122, -1e9)):
    print("to %s,%s:" % (x, y))
    print("  vehicle", distance(traci.vehicle.getDrivingDistance2D, "horiz", x, y))
    print("  person", distance(traci.person.getWalkingDistance2D, "p", x, y))
    print("  road", distance(traci.simulation.getDistance2D, 0, 0, x, y, False, True))
traci.close()
