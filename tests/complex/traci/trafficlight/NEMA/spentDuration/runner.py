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
# @date    2026-12-25


from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary('sumo'),
             "-n", "input_net.net.xml",
             "-r", "input_routes.rou.xml",
             "-a", "input_additional.add.xml",
             "--no-step-log",
             ] + sys.argv[1:])

tlsID = "2881"
state = traci.trafficlight.getRedYellowGreenState(tlsID)
lastChange = 0
for step in range(180):
    if step == 20:
        traci.trafficlight.setParameter(tlsID, "NEMA.cycleLength", "100")
        traci.trafficlight.setNemaOffset(tlsID, "30")
    traci.simulationStep()
    time = traci.simulation.getTime()
    newState = traci.trafficlight.getRedYellowGreenState(tlsID)
    if newState != state:
        state = newState
        lastChange = time - traci.simulation.getDeltaT()
    if time == lastChange + 1 or step % 10 == 0:
        # the time in cycle is only exposed by the saved state
        traci.simulation.saveState("saved.xml")
        timeInCycle = [int(t.cycleTime) / 1000. for t in sumolib.xml.parse("saved.xml", "tlLogic")
                       if t.programID == "NEMA"][0]
        print("time=%s state=%s sinceChange=%s spentDuration=%s timeInCycle=%s" % (
            time, state, time - lastChange, traci.trafficlight.getSpentDuration(tlsID), timeInCycle))
    if step == 60:
        traci.simulation.saveState("saved60.xml")
# loading a state from before the last signal change must not give a negative duration
traci.simulation.loadState("saved60.xml")
print("loaded time=%s spentDuration=%s" % (traci.simulation.getTime(), traci.trafficlight.getSpentDuration(tlsID)))
traci.close()
