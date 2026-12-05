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
# @author  Michael Behrisch

# @file    runner.py
# @author  OpenAI Codex
# @date    2026-12-04

import os
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(os.environ["SUMO_HOME"]) / "tools"))
import sumolib  # noqa


def run(binary, options):
    subprocess.run([sumolib.checkBinary(binary)] + options, check=True, stdout=subprocess.DEVNULL)


def check_network(path):
    tree = ElementTree.parse(path)
    junctions = tree.findall("junction")
    assert junctions and all("intLanes" not in junction.attrib for junction in junctions), path
    assert not tree.findall("edge[@function='internal']"), path
    return tree


grid = ["--grid", "--grid.number", "2", "--grid.length", "60"]
run("netgenerate", grid + ["--no-internal-links", "-o", "direct.net.xml"])
direct = check_network("direct.net.xml")

run("netconvert", ["-s", "direct.net.xml", "--xml-validation.net", "local", "-o", "roundtrip.net.xml"])
check_network("roundtrip.net.xml")

for junction in direct.findall("junction"):
    junction.set("intLanes", "")
direct.write("legacy.net.xml")
for path in ["direct.net.xml", "roundtrip.net.xml", "legacy.net.xml"]:
    net = sumolib.net.readNet(path, withInternal=True)
    assert len(net.getNodes()) == 4
    assert all(not any(node.getInternal()) for node in net.getNodes())

run("netgenerate", grid + ["-o", "with_links.net.xml"])
with_links = ElementTree.parse("with_links.net.xml")
assert with_links.findall("edge[@function='internal']")
assert any(junction.get("intLanes") for junction in with_links.findall("junction"))

print("Networks without internal links omit empty intLanes in both writers")
print("Readers accept networks written without internal links")
