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
# @author  Josh
# @date    2026-12-15

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

SUMO_HOME = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", "..")
sys.path.append(os.path.join(os.environ.get("SUMO_HOME", SUMO_HOME), "tools"))
import traci  # noqa
import sumolib  # noqa

traci.start([
    sumolib.checkBinary('sumo'),
    "-c", "sumo.sumocfg",
    "--weights.default-effort-traveltime",
] + sys.argv[1:])

vehID = "ego"
traci.simulationStep()
# middle (~7.2s), middle2 (~14.4s), middle3 (~28.8s)
# With default effort = traveltime, unset middle3 defaults to ~28.8s
traci.edge.setEffort("middle", 20.0)
traci.edge.setEffort("middle2", 25.0)
traci.vehicle.rerouteEffort(vehID)
print("route_middle_20:", traci.vehicle.getRoute(vehID))

# Raise middle effort above middle2 (25.0 < 28.8 < 40.0) -> pick middle2
traci.edge.setEffort("middle", 40.0)
traci.vehicle.rerouteEffort(vehID)
print("route_middle_40:", traci.vehicle.getRoute(vehID))

# Raise middle2 effort above middle3 traveltime (~28.8 < 40.0) -> pick middle3
traci.edge.setEffort("middle2", 40.0)
traci.vehicle.rerouteEffort(vehID)
print("route_middle2_40:", traci.vehicle.getRoute(vehID))

traci.simulationStep()
traci.close()
