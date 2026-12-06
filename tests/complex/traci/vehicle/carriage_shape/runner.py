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


import math
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa: E402
import traci  # noqa: E402
import traci.constants as tc  # noqa: E402

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml",
             "-r", "input_routes.rou.xml", "--no-step-log"] + sys.argv[1:])
try:
    traci.simulationStep(1)
    assert traci.vehicle.getShape("train") == ()
    assert traci.vehicle.getShape("roadVehicle") == ()
    traci.vehicle.subscribe("roadVehicle", (tc.VAR_SHAPE, tc.VAR_SPEED))
    subscription = traci.vehicle.getSubscriptionResults("roadVehicle")
    assert subscription[tc.VAR_SHAPE] == () and subscription[tc.VAR_SPEED] >= 0

    traci.simulationStep(3)
    straight = traci.vehicle.getShape("train")
    traci.simulationStep(6)
    bend = traci.vehicle.getShape("train")
    if "--mesosim" in sys.argv[1:]:
        assert straight == ()
        assert bend == ()
    else:
        assert len(straight) == len(bend) == 6
        assert all(math.isclose(y, 0) for x, y in straight)
        assert all(a[0] > b[0] for a, b in zip(straight, straight[1:]))
        assert math.dist(bend[0], traci.vehicle.getPosition("train")) < 1e-6
        assert bend[2][1] > 0 and bend[3][0] < 100
        assert bend[4][0] > bend[5][0]
    print("Straight:", tuple(tuple(round(p, 3) for p in point) for point in straight))
    print("Bend:", tuple(tuple(round(p, 3) for p in point) for point in bend))

    traci.simulationStep(23)
    body = traci.vehicle.getShape("body")
    if "--mesosim" in sys.argv[1:]:
        assert body == ()
    else:
        assert len(body) == 2 and body[0][0] > body[1][0]
    print("Without carriage dimensions:", tuple(tuple(round(p, 3) for p in point) for point in body))
finally:
    traci.close()
