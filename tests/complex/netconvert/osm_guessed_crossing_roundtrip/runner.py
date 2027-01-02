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
# @author  Mark Colley
# @date    2026-12-03

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib


def crossingJunctionShape(path):
    root = ET.parse(path).getroot()
    junction = root.find("./junction[@id='2071423333']")
    assert junction is not None
    assert any(
        edge.get("function") == "crossing" and edge.get("id").startswith(":2071423333_")
        for edge in root.findall("edge")
    )
    return junction.attrib["shape"]


netconvert = sumolib.checkBinary("netconvert")
subprocess.run(
    [
        netconvert,
        "--osm-files",
        "osm.xml",
        "--proj.utm",
        "--osm.sidewalks",
        "--crossings.guess",
        "--output-file",
        "from_osm.net.xml",
    ],
    check=True,
)
subprocess.run(
    [
        netconvert,
        "--sumo-net-file",
        "from_osm.net.xml",
        "--offset.disable-normalization",
        "--output-file",
        "reloaded.net.xml",
    ],
    check=True,
)

original = crossingJunctionShape("from_osm.net.xml")
reloaded = crossingJunctionShape("reloaded.net.xml")
if sumolib.fpdiff.diff([original], [reloaded], 0.0201):
    sys.stderr.write(f"Junction shape changed on reload.\n{original}\n{reloaded}\n")
    sys.exit(1)
print("The crossing junction shape is stable after reload.")
