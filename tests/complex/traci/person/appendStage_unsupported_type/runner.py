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
# @author  dubsector
# @date    2026-12-15

"""Stages of a type which cannot be created via TraCI must be rejected
instead of putting an empty stage into the person plan."""

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa
import traci.constants as tc  # noqa


def plan():
    return [repr(traci.person.getStage("person", index))
            for index in range(traci.person.getRemainingStages("person"))]


edgeID = "SC"

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net3.net.xml", "--no-step-log"])
traci.person.add("person", edgeID, 20)
traci.person.appendWalkingStage("person", [edgeID], -1)
before = plan()
for stageType in (tc.STAGE_WAITING_FOR_DEPART, tc.STAGE_ACCESS, tc.STAGE_TRANSHIP):
    stage = traci.person.getStage("person", 0)
    stage.type = stageType
    try:
        traci.person.appendStage("person", stage)
        print("appendStage accepted stage type", stageType)
    except traci.TraCIException as e:
        print("appendStage rejected stage type %s: %s" % (stageType, e))
    try:
        traci.person.replaceStage("person", 1, stage)
        print("replaceStage accepted stage type", stageType)
    except traci.TraCIException as e:
        print("replaceStage rejected stage type %s: %s" % (stageType, e))
    assert plan() == before, "the plan changed"
while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()
print("person arrived at", traci.simulation.getTime())
traci.close()
