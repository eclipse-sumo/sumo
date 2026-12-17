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

"""a speed factor distribution which cannot be sampled is rejected instead of
letting the next vehicle of that type wait forever for a valid sample"""

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"), "-c", "sumo.sumocfg"] + sys.argv[1:])
traci.simulationStep()
traci.vehicletype.copy("DEFAULT_VEHTYPE", "fast")
for function, value in ((traci.vehicletype.setSpeedDeviation, 0.5), (traci.vehicletype.setSpeedFactor, 122),
                        (traci.vehicletype.setSpeedFactor, 1.5), (traci.vehicletype.setSpeedDeviation, 5)):
    try:
        function("fast", value)
        print(function.__name__, value, "accepted")
    except traci.TraCIException as e:
        print(function.__name__, value, "rejected:", e)
    print("  speed factor %s deviation %s" % (traci.vehicletype.getSpeedFactor("fast"),
                                               traci.vehicletype.getSpeedDeviation("fast")))
    # routing builds a vehicle of the type which samples its speed factor
    print("  route", traci.simulation.findRoute("1fi", "2o", "fast").edges)
traci.close()
