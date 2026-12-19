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

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-03

import os
import sys
from pathlib import Path

sys.path.append(str(Path(os.environ["SUMO_HOME"]) / "tools"))
import sumolib
import traci

state_tests = Path(os.environ["TEXTTEST_HOME"]) / "complex" / "state"
parking_test = state_tests / "save_parking_lot"
traci.start(
    [
        sumolib.checkBinary("sumo"),
        "-n",
        str(state_tests / "net.net.xml"),
        "-r",
        str(parking_test / "input_routes.rou.xml"),
        "-a",
        str(parking_test / "input_additional.add.xml"),
        "--no-step-log",
        "--no-duration-log",
    ]
    + sys.argv[1:]
)
try:
    # The first vehicle has left the lot closest to the entrance.
    traci.simulationStep(30)
    print(traci.parkingarea.getVehicleIDs("P"), traci.vehicle.getPosition("second"))
    traci.simulation.saveState("parking.xml")

    # Reload the snapshot with both lots now occupied.
    traci.simulationStep(55)
    print(sorted(traci.parkingarea.getVehicleIDs("P")))
    traci.simulation.loadState("parking.xml")
    print(traci.parkingarea.getVehicleIDs("P"), traci.vehicle.getPosition("second"))
finally:
    traci.close()
