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

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

args = [
    "-n",
    "input_net2.net.xml",
    "-r",
    "input_routes.rou.xml",
    "--route-steps",
    "0",
    "--ignore-route-errors",
    "--no-step-log",
    "--no-warnings",
] + sys.argv[1:]
traci.start([sumolib.checkBinary("sumo")] + args)
try:
    sim = traci.simulation
    var = traci.constants.VAR_LAST_STEP_WARNINGS
    assert any("JE2013" in msg for msg in sim.getLastStepWarnings())
    traci.simulationStep()
    assert not sim.getLastStepWarnings()
    sim.saveState("saved.xml")
    for vehID in ("first", "second"):
        traci.vehicle.add(vehID, "westEast", depart="0")
    messages = list(sim.getLastStepWarnings())
    assert len(messages) == 2 and "'first'" in messages[0] and "'second'" in messages[1], messages
    assert all("in the past" in msg and not msg.endswith("\n") for msg in messages)
    assert list(sim.getLastStepWarnings()) == messages
    sim.subscribe([var])
    assert list(sim.getSubscriptionResults()[var]) == messages
    traci.simulationStep()
    assert not sim.getSubscriptionResults()[var] and not sim.getLastStepWarnings()
    traci.simulationStep(5)
    messages = list(sim.getLastStepWarnings())
    assert any("Departure speed for vehicle 'insertion'" in msg for msg in messages), messages
    assert list(sim.getSubscriptionResults()[var]) == messages
    sim.loadState("saved.xml")
    assert not any("'insertion'" in msg for msg in sim.getLastStepWarnings())
    traci.load(args)
    messages = list(sim.getLastStepWarnings())
    assert any("JE2013" in msg for msg in messages) and not any("'insertion'" in msg for msg in messages)
    print("Retrieved ordered simulation warnings during loading, client commands and a simulation step.")
finally:
    traci.close()
