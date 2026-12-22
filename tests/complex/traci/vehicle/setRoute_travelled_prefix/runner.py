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

"""Replace a route that starts within the driven part of a loop."""

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa: E402
import traci  # noqa: E402


network = os.path.join(os.environ["SUMO_HOME"], "tests", "sumo", "net.net.xml")
traci.start([sumolib.checkBinary("sumo"), "-n", network, "--no-step-log",
             "--default.speeddev", "0"] + sys.argv[1:])
try:
    initial = ("1fi", "1si", "1o") * 2 + ("1fi", "1si", "2o")
    traci.route.add("initial", initial)
    traci.vehicle.add("probe", "initial")
    for _ in range(650):
        traci.simulationStep()
        if "probe" in traci.vehicle.getIDList() and traci.vehicle.getRouteIndex("probe") == 5:
            break
    else:
        raise AssertionError("Vehicle did not complete the two laps")

    print("before:", traci.vehicle.getRoadID("probe"), traci.vehicle.getRouteIndex("probe"))
    try:
        traci.vehicle.setRoute("probe", initial[1:-1] + ("3o",))
    except traci.TraCIException:
        print("replacement rejected")
    print("after:", traci.vehicle.getRoadID("probe"), traci.vehicle.getRouteIndex("probe"))
    print("route:", " ".join(traci.vehicle.getRoute("probe")))
finally:
    traci.close()
