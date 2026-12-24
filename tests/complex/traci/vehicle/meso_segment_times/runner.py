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
from pathlib import Path
from xml.etree import ElementTree

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
import sumolib  # noqa
import traci  # noqa

test_home = Path(os.environ.get("TEXTTEST_HOME", sumo_home / "tests"))
scenario = test_home / "sumo" / "meso" / "lane_queue"
attributes = ("segment", "queue", "entryTime", "eventTime", "blockTime")
veh = traci.vehicle
veh_id = "l.1"
observed = {}
traci.start([sumolib.checkBinary("sumo"), "-n", str(scenario / "net.net.xml"), "-r",
             str(scenario / "input_routes.rou.xml"), "--mesosim", "--meso-lane-queue",
             "--fcd-output", "segments.xml", "--fcd-output.attributes", ",".join(attributes),
             "--precision", "3", "--no-step-log"])
try:
    for _ in range(35):
        time = traci.simulation.getTime()
        traci.simulationStep()
        if veh_id in veh.getIDList():
            observed[time] = (veh.getSegmentIndex(veh_id), veh.getLaneIndex(veh_id),
                              float(veh.getParameter(veh_id, "meso.entryTime")), veh.getLastActionTime(veh_id),
                              float(veh.getParameter(veh_id, "meso.blockTime")))
finally:
    traci.close()

expected = {}
for step in ElementTree.parse("segments.xml").getroot():
    vehicle = step.find("vehicle[@id='l.1']")
    if vehicle is not None:
        expected[float(step.get("time"))] = tuple(float(vehicle.get(attr)) for attr in attributes)
assert observed == expected, (observed, expected)
assert any(row[-1] >= 0 for row in observed.values())
assert any(row[-1] == -1 for row in observed.values())
print("TraCI and FCD agree before and during blocking")
