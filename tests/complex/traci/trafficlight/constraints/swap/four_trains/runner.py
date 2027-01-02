#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2009-2026 German Aerospace Center (DLR) and others.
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

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml",
             "-r", "input_routes.rou.xml", "-a", "input_additional.add.xml",
             "--time-to-teleport", "-1", "--no-step-log"] + sys.argv[1:])

swapped = traci.trafficlight.swapConstraints("A", "t0", "H", "t3")
for constraint in swapped:
    print("Reversed dependency: %s at %s waits for %s at %s" %
          (constraint.tripId, constraint.signalId, constraint.foeId, constraint.foeSignal))
print("Additional swaps:", len(swapped))

arrived = []
while traci.simulation.getMinExpectedNumber() and traci.simulation.getTime() < 300:
    traci.simulationStep()
    arrived.extend(traci.simulation.getArrivedIDList())
print("Arrived trains:", sorted(arrived))
traci.close()
