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
# @author  Mark Colley
# @date    2026-12-22

import math
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

samples = {"control": [], "skipping": []}
traci.start([sumolib.checkBinary("sumo")] + sys.argv[1:])
try:
    for _ in range(25):
        traci.simulationStep()
        for vehicle in traci.vehicle.getIDList():
            if len(samples[vehicle]) < 6:
                samples[vehicle].append((traci.vehicle.getLastActionTime(vehicle),
                                         traci.vehicle.getSpeed(vehicle),
                                         traci.vehicle.getAcceleration(vehicle)))
finally:
    traci.close()

control = samples["control"]
skipping = samples["skipping"]
assert len(control) == len(skipping) == 6, samples
assert len({action for action, _, _ in control}) > 3, control
assert len({action for action, _, _ in skipping}) == 1, skipping
acceleration = skipping[1][2]
assert acceleration > 0, skipping
for prev, current in zip(skipping[1:4], skipping[2:5]):
    assert math.isclose(current[2], acceleration), skipping
    assert math.isclose(current[1] - prev[1], acceleration), skipping
print("Skipped action steps continue the previous acceleration.")
