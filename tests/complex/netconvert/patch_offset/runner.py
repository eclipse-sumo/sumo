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

# @file    runner.py
# @author  Mark Colley
# @date    2026-11-30

import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa

netconvert = sumolib.checkBinary("netconvert")
netdiff = Path(os.environ["SUMO_HOME"]) / "tools/net/netdiff.py"


def run(*command):
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        print(result.stdout, result.stderr, file=sys.stderr)
        result.check_returncode()


Path("edit.nod.xml").write_text("""<nodes>
    <node id="J0" x="400" y="100"/>
    <node id="J1" x="610" y="105"/>
    <node id="J2" x="700" y="115"/>
</nodes>
""", encoding="utf-8")
Path("edit.edg.xml").write_text("""<edges>
    <edge id="E0" shape="400,100 560,90 610,105"/>
</edges>
""", encoding="utf-8")
Path("edit.con.xml").write_text("""<connections>
    <connection from="E0" to="E1" fromLane="0" toLane="0" shape="610,101 614,104"/>
</connections>
""", encoding="utf-8")

# Generate a changed network and represent it with a separate location offset.
run(netconvert, "-s", "input_net.net.xml", "-n", "edit.nod.xml", "-e", "edit.edg.xml", "-x", "edit.con.xml",
    "--offset.disable-normalization", "--no-turnarounds", "-o", "target.net.xml")
run(netconvert, "-s", "target.net.xml", "--offset.x", "100", "--offset.y", "200",
    "--offset.disable-normalization", "--no-turnarounds", "-o", "shifted.net.xml")
run(sys.executable, netdiff, "input_net.net.xml", "shifted.net.xml", "diff", "--copy", "location")
diff = ET.parse("diff.nod.xml")
location = diff.find("location")
assert location is not None and location.get("netOffset") == "100.00,200.00"

# J0's local x compares equal numerically across the frames. It still changed.
# The omitted coordinates on J0 and J2 must stay in the base frame.
assert diff.getroot()[0].tag == "location"
assert {node.get("id"): node.attrib for node in diff.findall("node")} == {
    "J0": {"id": "J0", "x": "500.00"},
    "J1": {"id": "J1", "x": "710.00", "y": "305.00"},
    "J2": {"id": "J2", "y": "315.00"},
}
run(netconvert, "-s", "input_net.net.xml", "-n", "diff.nod.xml", "-e", "diff.edg.xml",
    "-x", "diff.con.xml", "-i", "diff.tll.xml", "--offset.disable-normalization",
    "--no-turnarounds", "--plain-output-prefix", "patched", "-o", "patched.net.xml")
nodes = ET.parse("patched.nod.xml")
assert nodes.find("location").get("netOffset") == "0.00,0.00"
assert {node.get("id"): (node.get("x"), node.get("y")) for node in nodes.findall("node")} == {
    "J0": ("400.00", "100.00"), "J1": ("610.00", "105.00"), "J2": ("700.00", "115.00")}
assert ET.parse("patched.edg.xml").find("edge[@id='E0']").get("shape") == "400.00,100.00 560.00,90.00 610.00,105.00"
assert ET.parse("patched.con.xml").find("connection[@from='E0']").get("shape") == "610.00,101.00 614.00,104.00"
print("Reconstructed the node, edge and connection geometry in the base network frame.")
