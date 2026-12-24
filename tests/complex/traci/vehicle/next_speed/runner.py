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
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
             "--step-length", "0.5", "--no-step-log"])
try:
    traci.simulationStep()
    for vehicle in ("c", "t"):
        for speed in (0, 10, 30):
            lower = traci.vehicle.getMinNextSpeed(vehicle, speed)
            upper = traci.vehicle.getMaxNextSpeed(vehicle, speed)
            print(vehicle, speed, "%.3f" % lower, "%.3f" % upper)
    bounds = (traci.constants.VAR_MIN_NEXT_SPEED, traci.constants.VAR_MAX_NEXT_SPEED)
    traci.vehicle.subscribe("c", bounds, parameters={var: 10.0 for var in bounds})
    traci.simulationStep()
    subscribed = traci.vehicle.getSubscriptionResults("c")
    print("subscribed", subscribed[bounds[0]], subscribed[bounds[1]])
finally:
    traci.close()
