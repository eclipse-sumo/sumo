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

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml",
             "--step-length", "0.1", "--no-step-log"] + sys.argv[1:])
traci.trafficlight.setProgram("C", "off")
traci.route.add("across", ["NC", "CS"])
traci.vehicle.add("foe", "across", departSpeed="10")
traci.vehicle.setSpeedFactor("foe", 1)
# Query a straight minor movement while the foe approaches, crosses and leaves.
for time in (0.1, 3.5, 4.7, 8.3, 10.5):
    traci.simulationStep(time)
    link, = [item for item in traci.lane.getLinks("EC_0") if item[0] == "CW_0"]
    print(time, "open", bool(link[2]), "foe", bool(link[3]))
traci.trafficlight.setRedYellowGreenState("C", "r" * len(traci.trafficlight.getRedYellowGreenState("C")))
link, = [item for item in traci.lane.getLinks("EC_0") if item[0] == "CW_0"]
print("red", "open", bool(link[2]), "foe", bool(link[3]))
traci.close()
