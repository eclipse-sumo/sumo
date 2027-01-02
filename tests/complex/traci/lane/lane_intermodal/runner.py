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
# @author  Michael Behrisch
# @author  Daniel Krajzewicz
# @date    2011-03-04

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary('sumo'), "-n", "input_net3.net.xml",
             "--no-step-log"] + sys.argv[1:])
traci.simulationStep()

print("foes", traci.lane.getFoes("SC_3", "CN_3"))

for iLane in [":C_15_0", ":C_c0_0"]:
    try:
        print("internal foes for %s:" % iLane, traci.lane.getInternalFoes(iLane))
    except traci.TraCIException:
        pass

# a plain link, a link with an internal junction and the link behind that internal junction
for laneID, toLaneID in [("SC_3", "CN_3"), ("SC_4", "CW_4"), (":C_17_0", ":C_32_0")]:
    try:
        print("foes %s %s" % (laneID, toLaneID), traci.lane.getFoes(laneID, toLaneID))
        for internal, allFoes in [(True, False), (False, True), (True, True)]:
            print("  internal=%s allFoes=%s" % (internal, allFoes),
                  traci.lane.getFoes(laneID, toLaneID, internal, allFoes))
    except traci.TraCIException as e:
        print(e)

traci.close()
