#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
# @date    2026-12-25


from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

# the last lane is not listed in the variableParameter element
LANES = ("A1A2_0", "A0A1_0", "B1B2_0")


def printValues():
    values = [traci.lane.getParameter(lane, "myKey") for lane in LANES]
    print(traci.simulation.getTime(), values)


def step(number):
    for _ in range(number):
        traci.simulationStep()
        printValues()


def start(begin):
    print("begin", begin)
    traci.start([sumolib.checkBinary('sumo'),
                 "--no-step-log",
                 "-n", "input_net4.net.xml",
                 "-a", "input_additional.add.xml",
                 "-b", str(begin)] + sys.argv[1:])
    printValues()


start(0)
traci.simulation.saveState("state0.xml")
step(3)
traci.simulation.saveState("state3.xml")
step(4)
# loading a state restarts the steps
for state in ("state0.xml", "state3.xml"):
    traci.simulation.loadState(state)
    print("loaded", state)
    printValues()
    step(4)
traci.close()

# the steps before the begin time are applied during loading
start(5)
step(2)
traci.close()
