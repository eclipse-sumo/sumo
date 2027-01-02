#!/usr/bin/env python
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
# @date    2026-12-26

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

# c2 is read ahead at the start, c3 is loaded after the removal of c1 and reuses its internal id
traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml",
             "-r", "input_routes.rou.xml", "--route-steps", "5", "--delay", "0", "--no-step-log"])
traci.simulationStep()
traci.gui.toggleSelection("c1", "container")
print("c1 selected:", traci.gui.isSelected("c1", "container"))
traci.simulationStep(22)
for containerID in ("c2", "c3"):
    print(containerID, "selected:", traci.gui.isSelected(containerID, "container"))
traci.close()
