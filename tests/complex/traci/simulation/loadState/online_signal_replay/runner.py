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

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-04

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def report(label):
    program = traci.trafficlight.getProgram("C")
    state = traci.trafficlight.getRedYellowGreenState("C")
    duration = traci.trafficlight.getSpentDuration("C")
    online = next((logic.phases[0].state for logic in traci.trafficlight.getAllProgramLogics("C")
                   if logic.programID == "online"), "missing")
    print(f"{label}: {program} {state} for {duration:.0f}s, stored online state {online}")


cmd = [sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "--no-step-log"] + sys.argv[1:]
traci.start(cmd)
stateLength = len(traci.trafficlight.getRedYellowGreenState("C"))
traci.simulationStep(2)
traci.trafficlight.setRedYellowGreenState("C", "r" * stateLength)
traci.trafficlight.setLinkState("C", 0, "y")
traci.simulationStep(5)
traci.simulation.saveState("active.xml")
report("Saved active online program")
traci.trafficlight.setProgram("C", "0")
traci.simulation.saveState("inactive.xml")
traci.trafficlight.setRedYellowGreenState("C", "g" * stateLength)
traci.simulationStep(9)
traci.simulation.loadState("active.xml")
report("Quick reload over a later online state")
traci.close()

traci.start(cmd)
traci.simulation.loadState("active.xml")
report("Quick reload into a separate simulation")
traci.close()

traci.start(cmd + ["--load-state", "active.xml"])
report("Startup with active online program")
traci.close()

traci.start(cmd + ["--load-state", "inactive.xml"])
report("Startup with inactive online program")
traci.close()
