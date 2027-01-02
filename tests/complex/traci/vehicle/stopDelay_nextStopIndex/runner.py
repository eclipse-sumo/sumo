#!/usr/bin/env python
# -*- coding: utf-8 -*-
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
import traci.constants as tc  # noqa

sumoBinary = sumolib.checkBinary('sumo')
traci.start([sumoBinary,
             "-n", "input_net2.net.xml",
             "-r", "input_routes.rou.xml",
             "--stop-output", "stops.xml",
             "--use-stop-ended",
             "--no-step-log",
             ] + sys.argv[1:])

vehID = "v0"


def printDelays(*args):
    print(traci.simulation.getTime(), args,
          "%.2f" % traci.vehicle.getStopDelay(vehID, *args),
          "%.2f" % traci.vehicle.getStopArrivalDelay(vehID, *args))


# close also after errors, a libtraci client hangs otherwise
try:
    traci.simulationStep()
    printDelays()
    # index 6 and -1 do not refer to an upcoming stop
    for index in (0, 1, 2, 3, 4, 5, 6, -1):
        printDelays(index)
    varIDs = [tc.VAR_STOP_DELAY, tc.VAR_STOP_ARRIVALDELAY]
    parameters = {tc.VAR_STOP_DELAY: 1, tc.VAR_STOP_ARRIVALDELAY: 1}
    traci.vehicle.subscribe(vehID, varIDs, parameters=parameters)
    traci.vehicle.subscribeContext(vehID, tc.CMD_GET_VEHICLE_VARIABLE, 10, varIDs, parameters=parameters)
    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
        time = traci.simulation.getTime()
        # approaching and waiting at the first two stops
        if time in (5, 12, 25, 36):
            for index in (0, 1, 2, 3):
                printDelays(index)
            for name, result in (("subscription", traci.vehicle.getSubscriptionResults(vehID)),
                                 ("context", traci.vehicle.getContextSubscriptionResults(vehID).get(vehID, {}))):
                print(time, name, ["%.2f" % v for _, v in sorted(result.items())])
except TypeError as e:
    print(e, file=sys.stderr)
finally:
    traci.close()
