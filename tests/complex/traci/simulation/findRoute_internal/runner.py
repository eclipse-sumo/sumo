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
# @author  Josh
# @date    2026-12-14

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa


traci.start([sumolib.checkBinary('sumo'),
             "-n", "input_net4.net.xml",
             "--no-step-log",
             ] + sys.argv[1:])

# Normal edges to multi-hop internal edge (:C0_7 -> :C0_10) from issue #13791
print("C2C1->:C0_10", traci.simulation.findRoute("C2C1", ":C0_10"))
print("D1D2->:C0_10", traci.simulation.findRoute("D1D2", ":C0_10"))
print("D1C1->:C0_10", traci.simulation.findRoute("D1C1", ":C0_10"))

# Single-hop internal edge target
print("A0B0->:C0_6", traci.simulation.findRoute("A0B0", ":C0_6"))
print("A0B0->:C0_7", traci.simulation.findRoute("A0B0", ":C0_7"))

# Direct predecessor normal edge to internal edge with departPos > arrivalPos
print("B0C0->:C0_10_pos", traci.simulation.findRoute("B0C0", ":C0_10", departPos=50, arrivalPos=2))

# Continuity check against normal successor at arrivalPos=0
print("B0C0->:C0_10_full", traci.simulation.findRoute("B0C0", ":C0_10"))
print("B0C0->C0C1_0", traci.simulation.findRoute("B0C0", "C0C1", arrivalPos=0))

# Internal edge to downstream and upstream internal edges in same junction
print(":C0_7->:C0_10", traci.simulation.findRoute(":C0_7", ":C0_10", departPos=2, arrivalPos=3))
print(":C0_10->:C0_10_fwd", traci.simulation.findRoute(":C0_10", ":C0_10", departPos=1, arrivalPos=4))
print(":C0_10->:C0_10_loop", traci.simulation.findRoute(":C0_10", ":C0_10", departPos=4, arrivalPos=1))
print(":C0_10->:C0_7_loop", traci.simulation.findRoute(":C0_10", ":C0_7"))

# Negative arrivalPos and aggregated routing mode
print("C2C1->:C0_10_neg", traci.simulation.findRoute("C2C1", ":C0_10", arrivalPos=-2))
print("C2C1->:C0_10_agg", traci.simulation.findRoute(
    "C2C1", ":C0_10", routingMode=traci.constants.ROUTING_MODE_AGGREGATED))

# Disallowed destination internal edge and disallowed intermediate internal edge
traci.lane.setDisallowed(":C0_10_0", ["passenger"])
print("C2C1->:C0_10_disallowed", traci.simulation.findRoute("C2C1", ":C0_10"))
traci.lane.setDisallowed(":C0_10_0", [])

traci.lane.setDisallowed(":C0_7_0", ["passenger"])
print("C2C1->:C0_10_via_disallowed", traci.simulation.findRoute("C2C1", ":C0_10"))
traci.lane.setDisallowed(":C0_7_0", [])

traci.simulationStep()
traci.close()
