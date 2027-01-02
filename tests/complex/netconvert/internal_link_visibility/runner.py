#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2001-2026 German Aerospace Center (DLR) and others.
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
# @author  OpenAI Codex
# @date    2026-12-04

import os
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree

root = Path(os.environ["SUMO_HOME"])
sys.path.insert(0, str(root / "tools"))
import sumolib  # noqa

fixture = root / "tests/netconvert/import/XML/connections/visibility"
inputs = ["-n", str(fixture / "input_plain.nod.xml"), "-e", str(fixture / "input_plain.edg.xml")]


def convert(output, options):
    subprocess.run([sumolib.checkBinary("netconvert"), "-o", output] + options,
                   check=True, stdout=subprocess.DEVNULL)
    return ElementTree.parse(output).getroot()


def check(net, crossing):
    approach = net.find("connection[@from='SC'][@to='CW']")
    assert float(approach.get("visibility")) == 40
    first = net.find("edge/lane[@id='%s']" % approach.get("via"))
    internal = net.find("connection[@from='%s'][@to='CW']" % sumolib._laneID2edgeID(first.get("id")))
    assert internal.get("state") == "m"
    distance = 40 + float(first.get("length"))
    assert abs(float(internal.get("visibility")) - distance) < 0.011
    second = net.find("edge/lane[@id='%s']" % internal.get("via"))
    exit_link = net.find("connection[@from='%s'][@to='CW']" % sumolib._laneID2edgeID(second.get("id")))
    if crossing:
        assert exit_link.get("state") == "m"
        assert abs(float(exit_link.get("visibility")) - distance - float(second.get("length"))) < 0.02
    else:
        assert exit_link.get("state") == "M"
        assert exit_link.get("visibility") is None
    default_approach = net.find("connection[@from='NC'][@to='CE']")
    default_split = net.find("connection[@from='%s'][@to='CE']" % sumolib._laneID2edgeID(default_approach.get("via")))
    assert default_split.get("state") == "m"
    assert default_split.get("visibility") is None
    for straight in net.findall("connection[@from='WC'][@to='CE']"):
        assert float(straight.get("visibility")) in (50, 51)
        straight_exit = net.find("connection[@from='%s'][@to='CE']" % sumolib._laneID2edgeID(straight.get("via")))
        assert straight_exit.get("visibility") is None


base = convert("base.net.xml", inputs + ["-x", str(fixture / "input_plain.con.xml")])
check(base, crossing=False)
connections = ElementTree.parse(fixture / "input_plain.con.xml")
ElementTree.SubElement(connections.getroot(), "crossing", {"node": "C", "edges": "CW WC"})
connections.write("crossing.con.xml", encoding="utf-8")
crossing = convert("crossing.net.xml", inputs + ["-x", "crossing.con.xml", "--sidewalks.guess"])
check(crossing, crossing=True)
reimport = convert("reimport.net.xml", ["-s", "crossing.net.xml"])
check(reimport, crossing=True)
print("Visibility increases by the distance from the entrance to each minor internal link.")
