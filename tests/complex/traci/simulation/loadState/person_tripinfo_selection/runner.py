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
from xml.etree import ElementTree

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib
import traci


def ids(filename, tag):
    return sorted(node.get("id") for node in ElementTree.parse(filename).findall(tag))


def finish():
    try:
        while traci.simulation.getMinExpectedNumber():
            traci.simulationStep()
            if traci.simulation.getTime() > 1000:
                raise RuntimeError("Demand did not finish")
    finally:
        traci.close()


tripinfo = "selected-tripinfo.xml"
base = [sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "--no-step-log", "--no-duration-log",
        "--tripinfo-output", tripinfo, "--statistic-output", "statistic.xml"]
separate = ["--personinfo-output", "personinfo.xml"]
routes = ["-r", "input_routes.rou.xml"]

traci.start(base + routes + separate + ["--device.tripinfo.explicit", "keepVehicle",
                                       "--person-device.tripinfo.explicit", "p2"])
finish()
print("Vehicle records", ids(tripinfo, "tripinfo"))
print("Person records", ids("personinfo.xml", "personinfo"))
print("Walk count", ElementTree.parse("statistic.xml").find("pedestrianStatistics").get("number"))

traci.start(base + routes + ["--person-device.tripinfo.probability", "0.5",
                             "--person-device.tripinfo.deterministic", "--save-state.transportables"])
traci.simulationStep(1)
traci.simulation.saveState("snapshot.xml")
finish()
print("Before loading", ids(tripinfo, "personinfo"))

traci.start(base + ["--load-state", "snapshot.xml", "--person-device.tripinfo.probability", "0"])
finish()
print("After loading", ids(tripinfo, "personinfo"))


traci.start(base + routes + ["--save-state.transportables"])
traci.simulationStep(1)
traci.simulation.saveState("default-snapshot.xml")
finish()
print("Default before loading", ids(tripinfo, "personinfo"))

traci.start(base + ["--load-state", "default-snapshot.xml", "--person-device.tripinfo.probability", "0"])
finish()
print("Default after loading", ids(tripinfo, "personinfo"))
