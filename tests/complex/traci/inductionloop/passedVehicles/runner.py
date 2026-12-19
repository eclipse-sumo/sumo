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

import os
import sys
from xml.etree import ElementTree

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
             "-a", "input_additional.add.xml", "--no-step-log"] + sys.argv[1:])
loop = traci.inductionloop
detector = "loop"
try:
    if "--mesosim" in sys.argv:
        for getter in (loop.getIntervalPassedVehicleNumber, loop.getIntervalPassedVehicleIDs,
                       loop.getLastIntervalPassedVehicleNumber, loop.getLastIntervalPassedVehicleIDs):
            try:
                getter(detector)
            except traci.TraCIException as error:
                print(error)
            else:
                raise AssertionError("A mesoscopic detector returned completed passages")
    else:
        for time in (3, 4, 6, 9, 12):
            traci.simulationStep(time)
            print(time, "passed", loop.getIntervalPassedVehicleNumber(detector),
                  loop.getIntervalPassedVehicleIDs(detector), loop.getLastIntervalPassedVehicleNumber(detector),
                  loop.getLastIntervalPassedVehicleIDs(detector))
            if time == 9:
                traci.vehicle.remove("aborted")
finally:
    traci.close()

if "--mesosim" not in sys.argv:
    for interval in ElementTree.parse("counts.xml").iterfind("interval"):
        print(interval.get("end"), "contributed", interval.get("nVehContrib"))
