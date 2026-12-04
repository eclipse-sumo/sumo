#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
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
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def step_times(path):
    with open(path) as report:
        return [ET.fromstring(line).get("time") for line in report if line.lstrip().startswith("<step ")]


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "--no-step-log",
             "--log", "all.txt", "--error-log", "warnings.txt", "--message-log", "messages.txt",
             "--summary-output", "vehicles.xml", "--person-summary-output", "people.xml"] + sys.argv[1:])
try:
    traci.vehicletype.setEmergencyDecel("DEFAULT_VEHTYPE", 1)
    for step in range(2):
        message = "Application message %s" % step
        traci.simulation.writeMessage(message)
        traci.simulationStep()
        print("Vehicle summary", step_times("vehicles.xml"))
        print("Person summary", step_times("people.xml"))
        for log, marker in (("all.txt", message), ("messages.txt", message), ("warnings.txt", "emergencyDecel")):
            with open(log) as report:
                print(log, marker in report.read())
finally:
    traci.close()
