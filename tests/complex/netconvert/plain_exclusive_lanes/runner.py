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

"""Check which lanes and connections survive a plain XML round trip."""
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib

netconvert = sumolib.checkBinary("netconvert")
typemap = os.path.join(os.environ["SUMO_HOME"], "data", "typemap")
types = ",".join(os.path.join(typemap, name) for name in (
    "osmNetconvert.typ.xml", "osmNetconvertPedestrians.typ.xml", "osmNetconvertBicycle.typ.xml"))


def convert(*args):
    subprocess.check_call([netconvert, "--no-turnarounds", "--xml-validation", "local"] + list(args),
                          stdout=subprocess.DEVNULL)


def show_edge(edge):
    labels = ["/".join(mode for mode in ("pedestrian", "bicycle", "passenger") if lane.allows(mode))
              for lane in edge.getLanes()]
    print(edge.getID(), ", ".join(labels))


def show_lanes(filename):
    net = sumolib.net.readNet(filename)
    for edge in net.getEdges():
        show_edge(edge)
    for connection in net.getEdge("100").getConnections(net.getEdge("200")):
        print("Connected", connection.getFromLane().getID(), connection.getToLane().getID(),
              "passenger:", connection.getFromLane().allows("passenger")
              and connection.getToLane().allows("passenger"))


convert("--osm-files", "osm.xml", "--type-files", types, "--simple-projection", "-o", "original.net.xml")
convert("--sumo-net-file", "original.net.xml", "--plain-output-prefix", "plain")
print("Original")
show_lanes("original.net.xml")
edge_type = ET.parse("plain.typ.xml").getroot().find("type")
print("Exported type widths", edge_type.get("sidewalkWidth"), edge_type.get("bikeLaneWidth"))
convert("--node-files", "plain.nod.xml", "--edge-files", "plain.edg.xml", "--connection-files", "plain.con.xml",
        "--type-files", "plain.typ.xml", "-o", "reloaded.net.xml")
print("Reloaded")
show_lanes("reloaded.net.xml")

convert("--node-files", "plain.nod.xml,input_nodes.nod.xml", "--edge-files", "plain.edg.xml,input_edges.edg.xml",
        "--type-files", "plain.typ.xml", "-o", "authored.net.xml")
show_edge(sumolib.net.readNet("authored.net.xml").getEdge("authored"))
