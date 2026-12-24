#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib
import traci
from traci import constants as tc


def subscription(pos, radius):
    x, y = traci.simulation.convert2D("WC", pos)
    reference = f"reference_{pos}_{radius}"
    traci.poi.add(reference, x, y, (0, 0, 0))
    traci.poi.subscribeContext(reference, tc.CMD_GET_MULTIENTRYEXIT_VARIABLE, radius,
                              [tc.LAST_STEP_VEHICLE_NUMBER])
    result = traci.poi.getContextSubscriptionResults(reference) or {}
    print(pos, radius, sorted((detector, values[tc.LAST_STEP_VEHICLE_NUMBER]) for detector, values in result.items()))
    traci.poi.unsubscribeContext(reference, tc.CMD_GET_MULTIENTRYEXIT_VARIABLE, radius)
    traci.poi.remove(reference)


args = ["-n", "input_net2.net.xml", "--no-step-log", "--no-duration-log"]
traci.start([sumolib.checkBinary("sumo")] + args + ["-a", "input_additional.add.xml"])
try:
    subscription(60, 1)
    subscription(20, 10)
    subscription(20, 25)
    traci.load(args)
    traci.simulationStep()
    subscription(60, 1)
finally:
    traci.close()
