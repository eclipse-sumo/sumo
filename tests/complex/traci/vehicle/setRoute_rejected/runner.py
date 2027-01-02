#!/usr/bin/env python
# -*- coding: utf-8 -*-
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

from pathlib import Path
import os
import sys
from xml.etree.ElementTree import parse

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


def reject_route(edges, message):
    try:
        traci.vehicle.setRoute("ego", edges)
    except traci.TraCIException as error:
        assert message in str(error), error
    else:
        raise AssertionError("Route should have been rejected")
    assert traci.vehicle.getRouteID("ego") == "r0"
    assert traci.vehicle.getRoute("ego") == ("SC", "CN")


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml",
             "--no-step-log", "--no-warnings"] + sys.argv[1:])
try:
    traci.route.add("r0", ["SC", "CN"])
    traci.vehicle.add("ego", "r0")
    traci.simulationStep()
    assert traci.vehicle.getRoadID("ego") == "SC"

    print("Routes before replacement:", traci.route.getIDList())
    for _ in range(2):
        reject_route(["SC", "NC"], "No connection between edge 'SC' and edge 'NC'")
    print("Routes after disconnected replacement:", traci.route.getIDList())

    if traci.simulation.getOption("mesosim") != "true":
        for _ in range(300):
            if traci.vehicle.getRoadID("ego").startswith(":"):
                break
            traci.simulationStep()
        else:
            raise AssertionError("Vehicle did not reach the junction")
        reject_route(["SC", "CE"], "Vehicle is on junction-internal edge leading elsewhere")
        print("Routes after junction replacement:", traci.route.getIDList())

    state = Path("after-rejections.xml")
    traci.simulation.saveState(str(state))
    print("Routes in saved state:", sorted(route.get("id") for route in parse(state).iter("route")))

    traci.vehicle.setRoute("ego", ["SC", "CN", "NC"])
    assert traci.vehicle.getRoute("ego") == ("SC", "CN", "NC")
    print("Accepted replacement:", traci.vehicle.getRouteID("ego"))
    traci.vehicle.remove("ego")
    traci.simulationStep()
    print("Routes after vehicle removal:", traci.route.getIDList())
finally:
    traci.close()
