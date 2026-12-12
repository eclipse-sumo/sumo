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
# @author  OpenAI Codex
# @date    2026-12-04

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


net = os.path.join(os.environ["SUMO_HOME"], "tests", "sumo", "three_split.net.xml")
for begin, after_next_load in ((0, 31), (15, 41)):
    traci.start([sumolib.checkBinary("sumo"), "--net-file", net,
                 "--route-files", "input_routes.rou.xml", "--route-steps", "20",
                 "--begin", str(begin), "--no-step-log", "--no-duration-log"] + sys.argv[1:])
    print("begin", begin, "initial routes", traci.route.getIDList())
    traci.simulationStep(after_next_load - 1)
    traci.simulationStep()
    print("time", traci.simulation.getTime(), "new vehicles", traci.simulation.getLoadedIDList())
    traci.close()
