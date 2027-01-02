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
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
import warnings
from xml.etree import ElementTree

tools = Path(os.environ["SUMO_HOME"]) / "tools"
sys.path[:0] = [str(tools), str(tools / "import" / "gtfs")]
with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message=r"The 'mode\.chained_assignment' option is deprecated")
    import gtfs2pt  # noqa
import sumolib  # noqa
from sumolib.miscutils import PRACTICAL_INFINITY  # noqa


def replay_router(command, stdout=None):
    trips = ElementTree.parse(command[command.index("-r") + 1]).getroot().findall("trip")
    assert [(trip.get("id"), trip.get("from"), trip.get("to"), trip.get("type")) for trip in trips] == [
        ("0", "A", "B", "bus"), ("1", "D", "E", "bus"), ("2", "D", "F", "bus"),
        ("3", "A", "B", "trolleybus"), ("4", "D", "E", "trolleybus"),
    ]
    Path(command[command.index("-o") + 1]).write_text("""<routes>
    <vehicle id="0" type="bus">
        <route edges="C B"/>
    </vehicle>
    <vehicle id="1" type="bus">
        <route edges="D E"/>
    </vehicle>
</routes>
""", encoding="utf-8")
    return 0


def stop(net, edgeID):
    shape = net.getEdge(edgeID).getLane(0).getShape()
    x, y = sumolib.geomhelper.positionAtShapeOffset(shape, sumolib.geomhelper.polyLength(shape) / 2)
    lon, lat = net.convertXY2LonLat(x, y)
    return SimpleNamespace(lon=lon, lat=lat)


net = sumolib.net.readNet("net.net.xml")
options = SimpleNamespace(bulkPrefix="bulk", bulkThreads=1, reversalPenalty=1000,
                          radius=2.0, use_gtfs_stopids=False, verbose=False, config_as_string="")
geoRoutes = {"bus": {"truncated": [stop(net, "A"), stop(net, "B")],
                    "valid": [stop(net, "D"), stop(net, "E")],
                    "unreturned": [stop(net, "D"), stop(net, "F")]},
             "trolleybus": {"aliasTruncated": [stop(net, "A"), stop(net, "B")],
                            "aliasValid": [stop(net, "D"), stop(net, "E")]}}
assert gtfs2pt.OSM2SUMO_MODES["bus"] == gtfs2pt.OSM2SUMO_MODES["trolleybus"]
modePreferences = {mode: {} for mode in geoRoutes}
try:
    with patch.object(gtfs2pt.subprocess, "call", side_effect=replay_router):
        gtfs2pt.precomputeRoutes.__wrapped__(options, net, modePreferences, "net.net.xml", {}, {},
                                            gtfs2pt.StopLookup(None, net), options.radius, geoRoutes)
except KeyError as error:
    assert error.args == ((net.getEdge("C"), net.getEdge("B"), "bus"),), error
    print("Bulk routing raised KeyError for the returned C to B route.")
    sys.exit(0)

a, b, d, e, f = [net.getEdge(edgeID) for edgeID in "ABDEF"]
assert (a, b, True, "bus") not in net._routingCacheOD
fallback, cost = net.getFastestPath(a, b, vClass="bus", preferences={})
assert fallback is not None and [edge.getID() for edge in fallback] == ["A", "B"] and cost < PRACTICAL_INFINITY
cost, cached = net._routingCacheOD[(d, e, True, "bus")]
assert cached is not None and [edge.getID() for edge in cached] == ["D", "E"] and cost < PRACTICAL_INFINITY
assert net.getFastestPath(d, f, vClass="bus") == (None, PRACTICAL_INFINITY)
sameEdge, _ = net.getFastestPath(net.getEdge("A"), net.getEdge("A"), vClass="bus")
assert sameEdge is not None and [edge.getID() for edge in sameEdge] == ["A"]
print("The mismatched request uses fallback routing. The valid route is cached and the unreturned request stays unreachable.")
