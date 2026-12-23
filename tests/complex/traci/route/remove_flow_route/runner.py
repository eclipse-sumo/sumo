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

"""a route which is still used by a flow cannot be removed"""

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"), "-c", "sumo.sumocfg"] + sys.argv[1:])
traci.simulationStep()
for routeID in ("!flow", "unused"):
    try:
        traci.route.remove(routeID)
        print("removed route", routeID)
    except traci.TraCIException as e:
        print("could not remove route %s: %s" % (routeID, e))
print("routes", sorted(traci.route.getIDList()))
for step in range(20):
    traci.simulationStep()
print(traci.simulation.getTime(), "vehicles", traci.vehicle.getIDList())
traci.close()
