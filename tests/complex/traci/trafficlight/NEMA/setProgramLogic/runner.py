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
# @date    2026-12-26


from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

ADDITIONAL = "input_additional.add.xml"


def getLogic(tlsID, programID):
    return [logic for logic in traci.trafficlight.getAllProgramLogics(tlsID) if logic.programID == programID][0]


def printPhases(logic):
    print(logic.programID)
    for phase in logic.phases:
        print(phase)


traci.start([sumolib.checkBinary('sumo'),
             "-n", "input_net.net.xml",
             "-r", "input_routes.rou.xml",
             "-a", ADDITIONAL + ",input_additional2.add.xml",
             "--no-step-log",
             ] + sys.argv[1:])

tlsID = "2881"
logic = getLogic(tlsID, "NEMA")
printPhases(logic)
# TraCI returns neither the offset nor vehext, yellow and red
logic.offset = 10
program = sumolib.net.readNet(ADDITIONAL, withPrograms=True).getTLS(tlsID).getPrograms()["NEMA"]
print(program.toXML(tlsID))
logic.phases = program.getPhases()
logic.programID = "N2"
traci.trafficlight.setProgramLogic(tlsID, logic)
printPhases(getLogic(tlsID, "N2"))
for step in range(150):
    traci.simulationStep()
print(traci.trafficlight.getProgram(tlsID))

traci.close()
