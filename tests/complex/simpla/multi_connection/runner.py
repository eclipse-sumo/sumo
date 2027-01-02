#!/usr/bin/env python
# -*- coding: utf-8 -*-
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
# @date    2026-11-26

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa
import simpla  # noqa

binary = sumolib.checkBinary("sumo" if "nogui" in sys.argv else "sumo-gui")

def assertUnmanaged():
    try:
        simpla.getPlatoonLeaderIDList()
    except simpla.SimplaException:
        return
    raise AssertionError("A connection without a manager returned platoons")


traci.start([binary, "-c", "sumo.sumocfg", "--step-length", "0.5"], label="simA")
traci.start([binary, "-n", "input_net.net.xml", "-r", "input_routes2.rou.xml",
             "--no-step-log", "--step-length", "0.5"], label="simB")
a = traci.getConnection("simA")
b = traci.getConnection("simB")
simpla.load("simpla.cfg.xml", connectionLabel="simA")
assert traci.getLabel() == "simB"
assertUnmanaged()
simpla.load(os.path.join("data", "simB.simpla.xml"))

for _ in range(50):
    a.simulationStep()
    b.simulationStep()
assert traci.getLabel() == "simB"

leaders_a = sorted(simpla.getPlatoonLeaderIDList("simA"))
leaders_b = sorted(simpla.getPlatoonLeaderIDList())
assert leaders_a and all(v.startswith("v.") for v in leaders_a), leaders_a
assert leaders_b and all(v.startswith("b.") for v in leaders_b), leaders_b
assert simpla.getAveragePlatoonLength("simA") > 1
assert simpla.getAveragePlatoonLength() == 1
assert simpla.getAveragePlatoonSpeed("simA") > 0
for connection, leaders in (("simA", leaders_a), ("simB", leaders_b)):
    leader = leaders[0]
    platoon_id = simpla.getPlatoonID(leader, connection)
    info = simpla.getPlatoonInfo(platoon_id, connection)
    assert info["members"][0] == leader, info
    assert platoon_id in simpla.getPlatoonIDList(info["laneID"].rsplit("_", 1)[0], connection)
print("The two simulations keep separate platoons and size limits.")

simpla.stop("simA")
assert traci.getLabel() == "simB"
b.simulationStep()
assert sorted(simpla.getPlatoonLeaderIDList()) == leaders_b
print("Stopping simA leaves simB active.")

# Reload while vehicles are already present, then step A with no current connection.
simpla.load("simpla.cfg.xml", connectionLabel="simA")
traci.close()
a.simulationStep()
assert simpla.getPlatoonLeaderIDList("simA")
print("An explicitly selected connection can step after the active connection closes.")
simpla.stop("simA")
a.close()

# The reused label must not inherit the manager from the closed connection.
traci.start([binary, "-c", "sumo.sumocfg", "--step-length", "0.5"], label="simB")
assertUnmanaged()
traci.close()
print("A reused connection label starts without a manager.")
