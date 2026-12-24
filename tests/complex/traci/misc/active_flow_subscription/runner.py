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

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "--no-step-log", "--no-duration-log"])
try:
    traci.route.add("route", ["1si"])
    traci.vehicle.add("template", "route", departSpeed="max")
    traci.simulationStep()

    traci.vehicle.setFlowParameter("template", "period", 4)
    traci.vehicle.setFlowParameter("template", "end", 100)
    flow_param = traci.constants.VAR_FLOW_PARAMETER
    traci.vehicle.subscribe("template", [flow_param], parameters={flow_param: "period"})
    traci.vehicle.subscribe("template", [traci.constants.VAR_SPEED], end=100)
    traci.vehicle.subscribeContext("template", traci.constants.CMD_GET_VEHICLE_VARIABLE, 100,
                                   [traci.constants.VAR_SPEED])

    for _ in range(80):
        traci.simulationStep()
        if "template" in traci.simulation.getArrivedIDList():
            break
    else:
        raise AssertionError("Template vehicle did not arrive.")

    assert traci.vehicle.getFlowParameter("template", "period") == 4
    assert traci.vehicle.getSubscriptionResults("template") == {flow_param: 4}
    assert not traci.vehicle.getContextSubscriptionResults("template")

    traci.vehicle.setFlowParameter("template", "end", traci.simulation.getTime())
    traci.simulationStep()
    assert not traci.vehicle.getSubscriptionResults("template")
    print("Flow subscription survives vehicle arrival and ends with the flow.")
finally:
    traci.close()
