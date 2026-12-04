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

import math
import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def stopline_gap():
    traci.simulationStep(traci.simulation.getTime() + 30)
    lane = traci.vehicle.getLaneID("ego")
    assert lane == "1si_0", lane
    return traci.lane.getLength(lane) - traci.vehicle.getLanePosition("ego")


param = "junctionModel.jmStoplineGap"
microscopic = "--mesosim" not in sys.argv
traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
             "--step-length", "0.2", "--no-step-log", "--no-duration-log"] + sys.argv[1:])
try:
    traci.trafficlight.setRedYellowGreenState("0", "r" * len(traci.trafficlight.getRedYellowGreenState("0")))
    traci.vehicletype.copy("t0", "unchanged")
    assert traci.vehicletype.getParameter("t0", param) == "8.000"
    if microscopic:
        assert math.isclose(stopline_gap(), 8.0, abs_tol=0.01)
    traci.vehicletype.setParameter("t0", param, "3.50E+0")
    assert traci.vehicletype.getParameter("t0", param) == "3.50E+0"
    assert traci.vehicletype.getParameter("unchanged", param) == "8.000"
    if microscopic:
        assert math.isclose(stopline_gap(), 3.5, abs_tol=0.01)
    traci.simulation.saveState("jmstate.xml")
    traci.vehicletype.setParameter("t0", param, "1")
    traci.simulation.loadState("jmstate.xml")
    assert traci.vehicletype.getParameter("t0", param) == "3.50E+0"
    if microscopic:
        assert math.isclose(stopline_gap(), 3.5, abs_tol=0.01)
finally:
    traci.close()

print("Junction-model parameter updated and reloaded.")
