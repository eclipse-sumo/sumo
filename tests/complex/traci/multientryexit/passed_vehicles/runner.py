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

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "-a", "input_additional.add.xml",
             "--default.speeddev", "0", "--no-step-log"] + sys.argv[1:])
try:
    det = traci.multientryexit
    print("initial", det.getLastStepPassedVehicleIDs("det"))
    var = traci.constants.LAST_STEP_PASSED_VEHICLE_ID_LIST
    det.subscribe("det", [var])
    traci.route.add("north", ["SC", "CN"])
    traci.vehicle.add("B", "north", departLane="0", departSpeed="10")
    traci.vehicle.add("A", "north", departLane="1", departSpeed="10")
    traci.vehicle.add("removed", "north", depart="6", departLane="0", departSpeed="10")
    for _ in range(12):
        traci.simulationStep()
        passed = det.getLastStepPassedVehicleIDs("det")
        inside = det.getLastStepVehicleIDs("det")
        assert tuple(passed) == tuple(det.getSubscriptionResults("det")[var])
        assert len(passed) == det.getLastIntervalVehicleSum("det")
        if inside or passed:
            print("inside", tuple(inside), "passed", tuple(passed))
        if "removed" in inside:
            traci.vehicle.remove("removed")
    print("final", det.getLastStepPassedVehicleIDs("det"))
finally:
    traci.close()
