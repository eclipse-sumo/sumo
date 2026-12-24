#!/usr/bin/env python
# -*- coding: utf-8 -*-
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
import sumolib  # noqa: E402
import traci  # noqa: E402
from traci import constants as tc  # noqa: E402


def context(ref):
    return set(traci.vehicle.getContextSubscriptionResults(ref))


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "--no-step-log"] + sys.argv[1:])
try:
    veh = traci.vehicle
    traci.route.add("route", ["WC", "CE"])
    traci.vehicletype.copy("DEFAULT_VEHTYPE", "transit")
    traci.vehicletype.setVehicleClass("transit", "bus")
    for ref, pos, kind in (
        ("ego", "5", "DEFAULT_VEHTYPE"),
        ("peer", "35", "DEFAULT_VEHTYPE"),
        ("bus", "65", "transit"),
    ):
        veh.add(ref, "route", typeID=kind, departPos=pos)
    traci.simulationStep()
    veh.subscribe("peer", [tc.VAR_ROAD_ID])
    for ref in ("peer", "ego"):
        veh.subscribeContext(ref, tc.CMD_GET_VEHICLE_VARIABLE, 200, [tc.VAR_ROAD_ID])
    expected = context("ego")
    assert context("peer") == expected
    if traci.simulation.getOption("mesosim").lower() not in ("true", "1"):
        assert expected == {"ego", "peer", "bus"}
    filtered = expected & {"bus"}
    snapshot = veh.getContextSubscriptionResults("ego")
    veh.addSubscriptionFilterVClass(["bus"])
    assert not context("ego") and not veh.getAllContextSubscriptionResults().get("ego")
    assert set(snapshot) == expected
    assert context("peer") == expected
    assert veh.getSubscriptionResults("peer")[tc.VAR_ROAD_ID] == "WC"
    traci.simulationStep()
    assert context("ego") == filtered and context("peer") == expected
    veh.addSubscriptionFilterVType(["transit"])
    assert not context("ego")
    traci.simulationStep()
    assert context("ego") == filtered
    veh.subscribe("peer", [tc.VAR_SPEED])
    try:
        veh.addSubscriptionFilterVType(["missing"])
    except traci.TraCIException:
        pass
    else:
        raise AssertionError("Filter without an active context was accepted")
    assert context("ego") == filtered
finally:
    traci.close()
print("Filter changes invalidate only the affected observations until the next step.")
