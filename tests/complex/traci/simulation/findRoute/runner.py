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
# @author  Jakob Erdmann
# @date    2011-03-04


from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa


version = traci.start([sumolib.checkBinary('sumo'),
                       "-n", "input_net4.net.xml",
                       "--no-step-log",
                       ] + sys.argv[1:])

print("findRoute", traci.simulation.findRoute("A0B0", "C0D0"))
print("findRoute", traci.simulation.findRoute("A0B0", "C0D0", departPos=50))
print("findRoute", traci.simulation.findRoute("A0B0", "C0D0", departPos=-20))
print("findRoute", traci.simulation.findRoute("A0B0", "C0D0", arrivalPos=10))
print("findRoute", traci.simulation.findRoute("A0B0", "C0D0", departPos=50, arrivalPos=-50))
print("findRoute", traci.simulation.findRoute("A0B0", "A0B0"))
print("findRoute", traci.simulation.findRoute("A0B0", "A0B0", departPos=80, arrivalPos=20))

# The U-turn at A0 has two internal connectors.
for first, last in [("A1A0", ":A0_1"), ("A1A0", ":A0_4"), (":A0_1", ":A0_4"), (":A0_4", "A0A1")]:
    route = traci.simulation.findRoute(first, last, departPos=-1, arrivalPos=0.5)
    print("partial route", route.edges, round(route.length, 2), round(route.travelTime, 3))

# A trip can end before a blocked successor. It cannot cross a blocked connector.
traci.lane.setDisallowed("A0A1_0", ["passenger"])
print("before closure", traci.simulation.findRoute("A1A0", ":A0_4").edges)
print("blocked reverse", traci.simulation.findRoute(":A0_4", ":A0_1").edges)
traci.lane.setDisallowed(":A0_1_0", ["passenger"])
print("blocked connector", traci.simulation.findRoute("A1A0", ":A0_4").edges)
traci.close()
