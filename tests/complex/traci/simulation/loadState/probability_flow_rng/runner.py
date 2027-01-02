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
from pathlib import Path

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def sampled_vehicles():
    result = []
    for time in range(41, 56):
        traci.simulationStep(time)
        result.append(traci.simulation.getLoadedIDList())
    return result


# The test network belongs to the checkout, including when SUMO is installed from a wheel.
net = str(Path(__file__).resolve().parents[5] / "sumo" / "three_split.net.xml")
options = [sumolib.checkBinary("sumo"), "-n", net, "-r", "input_routes.rou.xml",
           "--no-step-log", "--no-duration-log", "--save-state.rng", "--route-steps", "0"] + sys.argv[1:]
traci.start(options)
traci.simulationStep(40)
traci.simulation.saveState("checkpoint.xml")
expected = sampled_vehicles()
traci.simulation.loadState("checkpoint.xml")
print("Quick reload reproduces the sampled vehicles", sampled_vehicles() == expected)
traci.close()

traci.start(options + ["--load-state", "checkpoint.xml"])
print("Startup reproduces the sampled vehicles", sampled_vehicles() == expected)
traci.close()
