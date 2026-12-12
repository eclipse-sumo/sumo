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


import math
import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


for begin in (0, 100):
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
                 "-a", "input_additional.add.xml", "--no-step-log", "--no-duration-log",
                 "--begin", str(begin)] + sys.argv[1:])
    print("Begin %s, initial occupancy is zero: %s" % (
        begin, traci.inductionloop.getIntervalOccupancy("loop") == 0))
    traci.vehicle.add("vehicle", "route", typeID="car", departSpeed="max")
    traci.simulationStep(begin + 20)
    # The 5 m car passes the loop at 10 m/s during this 20 s interval.
    occupancy = traci.inductionloop.getIntervalOccupancy("loop")
    print("Begin %s, occupied for 2.5 percent: %s" % (
        begin, math.isclose(occupancy, 2.5, abs_tol=0.001)))
    traci.close()
