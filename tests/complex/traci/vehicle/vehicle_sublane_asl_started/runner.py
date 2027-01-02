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
# @date    2026-12-03

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"),
             "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
             "--lanechange-output", "lanechanges.xml",
             "--lanechange-output.started", "--lanechange-output.ended",
             "--lateral-resolution", "0.8", "--step-length", "0.1",
             "--default.action-step-length", "1.0", "--default.speeddev", "0",
             "--no-step-log", "--no-duration-log"] + sys.argv[1:])
traci.simulationStep()
traci.vehicle.setLaneChangeMode("v0", 0b0100000000)
for time, distance in ((0.4, 0.4), (2.1, -0.3)):
    traci.simulationStep(time)
    traci.vehicle.changeSublane("v0", distance)
traci.simulationStep(3.4)
traci.close()
