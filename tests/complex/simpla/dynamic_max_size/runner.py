#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2001-2026 German Aerospace Center (DLR) and others.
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
import simpla  # noqa
import sumolib  # noqa
import traci  # noqa


def wait_for_sizes(expected):
    for _ in range(140):
        traci.simulationStep()
        sizes = sorted(len(simpla.getPlatoonInfo(simpla.getPlatoonID(leader))["members"])
                       for leader in simpla.getPlatoonLeaderIDList())
        if sizes == expected:
            print("Platoon sizes:", sizes)
            return
    raise AssertionError("Expected %s, got %s" % (expected, sizes))


scenario = os.path.join(os.path.dirname(__file__), "..", "max_size", "sumo.sumocfg")
traci.start([sumolib.checkBinary("sumo"), "-c", scenario, "--step-length", "0.5"])
try:
    simpla.load("simpla.cfg.xml")
    wait_for_sizes([2, 2])
    simpla.setMaxVehicles(4)
    wait_for_sizes([4])
    simpla.setMaxVehicles(2)
    wait_for_sizes([2, 2])
finally:
    simpla.stop()
    traci.close()
