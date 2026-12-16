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
# @author  blessedefe4real
# @date    2026-12-02

# a context subscription to the id list (or count) must only return the vehicles in the context

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

tc = traci.constants
traci.start([sumolib.checkBinary('sumo'), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
             "--no-step-log"] + sys.argv[1:])
for step in range(60):
    traci.simulationStep()
    if step == 0:
        traci.vehicle.subscribeContext("f.0", tc.CMD_GET_VEHICLE_VARIABLE, 300,
                                       [tc.TRACI_ID_LIST, tc.ID_COUNT, tc.VAR_SPEED])
print("all vehicles", traci.vehicle.getIDList())
for vehID, values in sorted(traci.vehicle.getContextSubscriptionResults("f.0").items()):
    print(vehID, "idList", sorted(values[tc.TRACI_ID_LIST]), "count", values[tc.ID_COUNT],
          "speed", round(values[tc.VAR_SPEED], 2))
traci.close()
