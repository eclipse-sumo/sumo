#!/usr/bin/env python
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

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

for detectors in (("left1",), ("left5",), ("left1", "left5")):
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-a", "input_additional.add.xml",
                 "--step-length", "0.1", "--no-step-log", "--no-duration-log"] + sys.argv[1:])
    try:
        traci.trafficlight.setProgram("0", "staggered")
        for detector in detectors:
            traci.lanearea.overrideVehicleNumber(detector, 1)

        traci.simulationStep(90)
        atUpdate = traci.trafficlight.getPhaseName("0")
        traci.trafficlight.setNemaMaxGreens("0", [10.2, 24.2, 0, 38, 10.2, 24.2, 0, 38])
        sideGreen = None
        while traci.simulation.getTime() < 140:
            traci.simulationStep()
            if traci.trafficlight.getPhaseName("0") == "4+8":
                sideGreen = traci.simulation.getTime()
                break
        print(",".join(detectors), "at update", atUpdate, "side green at", sideGreen)
    finally:
        traci.close()
