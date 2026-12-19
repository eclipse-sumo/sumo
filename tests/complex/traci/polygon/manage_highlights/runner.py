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

traci.start(
    [
        sumolib.checkBinary("sumo"),
        "-n",
        "input_net2.net.xml",
        "-r",
        "input_routes.rou.xml",
        "--no-step-log",
        "--no-warnings",
    ]
    + sys.argv[1:]
)
try:
    traci.simulationStep()
    obj = "shared"
    veh, poi, polygon = traci.vehicle, traci.poi, traci.polygon
    poi.add(obj, 10, 10, (0, 255, 0))
    assert not veh.getHighlightIDs(obj) and not poi.getHighlightIDs(obj)
    veh.highlight(obj, type=200)
    (high,) = veh.getHighlightIDs(obj)
    veh.highlight(obj, type=1)
    low, second = veh.getHighlightIDs(obj)
    assert second == high
    poi.highlight(obj, type=200)
    (marker,) = poi.getHighlightIDs(obj)
    assert len({low, high, marker}) == 3
    veh.highlight(obj, type=200)
    low2, replacement = veh.getHighlightIDs(obj)
    assert low2 == low and replacement != high and high not in polygon.getIDList()
    polygon.remove(low)
    polygon.add(low, [(0, 0), (1, 0), (1, 1)], (0, 0, 0))
    veh.removeHighlight(obj, 1)
    assert low in polygon.getIDList() and list(veh.getHighlightIDs(obj)) == [replacement]
    var = traci.constants.VAR_HIGHLIGHT
    for domain in (veh, poi):
        domain.subscribe(obj, [var])
        assert list(domain.getSubscriptionResults(obj)[var]) == list(domain.getHighlightIDs(obj))
    veh.removeHighlight(obj, 200)
    assert not veh.getHighlightIDs(obj) and list(poi.getHighlightIDs(obj)) == [marker]
    poi.highlight(obj, alphaMax=64, duration=2, type=42)
    for _ in range(4):
        traci.simulationStep()
    assert list(poi.getSubscriptionResults(obj)[var]) == [marker]
    poi.unsubscribe(obj)
    poi.removeHighlight(obj)
    poi.removeHighlight(obj)
    assert not poi.getHighlightIDs(obj) and marker not in polygon.getIDList()
    veh.highlight(obj)
    (vehicle_marker,) = veh.getHighlightIDs(obj)
    poi.highlight(obj)
    (poi_marker,) = poi.getHighlightIDs(obj)
    poi.remove(obj)
    assert poi_marker not in polygon.getIDList() and vehicle_marker in polygon.getIDList()
    for _ in range(60):
        traci.simulationStep()
        if obj in traci.simulation.getArrivedIDList():
            break
    assert obj in traci.simulation.getArrivedIDList()
    assert vehicle_marker not in polygon.getIDList() and low in polygon.getIDList()
    print("Vehicle and POI highlight IDs followed replacement, subscriptions, expiry and removal.")
finally:
    traci.close()
