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
from pathlib import Path

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start(
    [
        sumolib.checkBinary("sumo"),
        "-n",
        "input_net2.net.xml",
        "-r",
        "input_routes.rou.xml",
        "--route-steps",
        "0",
        "--tripinfo-output",
        "trips.xml",
        "--vehroute-output",
        "routes.xml",
        "--no-step-log",
    ]
    + sys.argv[1:]
)
try:
    traci.simulationStep()
    veh = traci.vehicle
    length = traci.lane.getLength("CE_0")
    meso = traci.simulation.getOption("mesosim").lower() in ("true", "1")
    veh.changeTarget("live", "CE", "1", "center", "4")
    assert list(veh.getRoute("live")) == ["WC", "CE"]
    # Changing only the speed keeps both earlier settings, even on the same route.
    veh.changeTarget("live", "CE", "", "", "1")
    veh.changeTarget("pending", "CE", "", "-10")
    veh.changeTarget("legacy", "CE")
    veh.changeTarget("loop", "WC", "", "15")
    loop = list(veh.getRoute("loop"))
    assert len(loop) > 1 and loop[0] == loop[-1] == "WC", loop
    for _ in range(500):
        if traci.simulation.getMinExpectedNumber() == 0:
            break
        traci.simulationStep()
    assert traci.simulation.getMinExpectedNumber() == 0
finally:
    traci.close()

trips = {v.get("id"): v for v in ET.parse("trips.xml").iter("tripinfo")}
routes = {v.get("id"): v for v in ET.parse("routes.xml").iter("vehicle")}
for ident, lane, position, speed, pos_option in (
    ("live", "1", length / 2, 1, "center"),
    ("pending", "0", length - 10, 2, "-10"),
    ("legacy", "0", 20, 3, "20"),
):
    trip, route = trips[ident], routes[ident]
    assert abs(float(trip.get("arrivalPos")) - position) <= 0.01, (ident, trip.attrib)
    if not meso:
        assert trip.get("arrivalLane") == "CE_" + lane, trip.attrib
        assert abs(float(trip.get("arrivalSpeed")) - speed) <= 0.01, trip.attrib
    assert route.get("arrivalLane") == lane and float(route.get("arrivalSpeed")) == speed, route.attrib
    if pos_option == "center":
        assert route.get("arrivalPos") == pos_option, route.attrib
    else:
        assert float(route.get("arrivalPos")) == float(pos_option), route.attrib
assert float(trips["loop"].get("arrivalPos")) == 15

# The old destination has three lanes and the new destination has only one.
traci.start(
    [sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "--no-step-log", "--error-log", "lane.log"] + sys.argv[1:]
)
try:
    traci.route.add("original", ["1fi", "1si"])
    traci.vehicle.add("redirected", "original", arrivalLane="1")
    traci.simulationStep()
    traci.vehicle.changeTarget("redirected", "2o", "0")
    assert traci.vehicle.getRoute("redirected")[-1] == "2o"
finally:
    traci.close()
assert "given lane '2o_1'" not in Path("lane.log").read_text()
print("Arrival options changed the route and trip outcomes for active and loaded vehicles.")
