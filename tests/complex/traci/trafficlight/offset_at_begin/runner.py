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

import sys

import sumolib
import traci

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml",
             "-a", "input_additional.add.xml", "--begin", "27.25", "--step-length", "0.25",
             "--no-step-log"] + sys.argv[1:])
tls = "C"

for program, offset in (("positive", 6.25), ("negative", -6.25)):
    traci.trafficlight.setProgram(tls, program)
    print(program, "XML phase", traci.trafficlight.getPhase(tls),
          "next switch", traci.trafficlight.getNextSwitch(tls))
    logic = next(logic for logic in traci.trafficlight.getAllProgramLogics(tls)
                 if logic.programID == program)
    logic.programID = "traci-" + program
    logic.offset = offset
    traci.trafficlight.setProgramLogic(tls, logic)
    print(program, "TraCI phase", traci.trafficlight.getPhase(tls),
          "next switch", traci.trafficlight.getNextSwitch(tls))

traci.close()
