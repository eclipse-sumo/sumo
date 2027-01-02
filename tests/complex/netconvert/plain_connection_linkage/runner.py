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

"""
Apply netdiff signal index changes to a network with an existing signal program.
"""
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
import sumolib  # noqa

netconvert = sumolib.checkBinary("netconvert")
netdiff = sumo_home / "tools" / "net" / "netdiff.py"


def run(*args):
    result = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    assert result.returncode == 0, result.stderr


def get_connection(filename):
    return ET.parse(filename).getroot().find(
        'connection[@from="SC"][@to="CW"][@fromLane="2"][@toLane="2"]')


source = "input_net.net.xml"
for secondary in (8, None):
    destination = ET.parse(source)
    signal = destination.getroot().find('connection[@from="SC"][@to="CW"][@fromLane="2"][@toLane="2"]')
    if secondary is None:
        del signal.attrib["linkIndex2"]
    else:
        signal.set("linkIndex2", str(secondary))
    destination.write("dest.net.xml", encoding="utf-8")
    run(sys.executable, str(netdiff), source, "dest.net.xml", "diff")
    run(netconvert, "-s", source, "-x", "diff.con.xml", "-o", "patched.net.xml")
    patched = get_connection("patched.net.xml")
    assert patched.get("tl") == "C"
    assert patched.get("linkIndex") == "14"
    assert patched.get("linkIndex2") == signal.get("linkIndex2"), patched.attrib

legacy = ET.Element("tlLogics")
ET.SubElement(legacy, "connection", {"from": "SC", "to": "CW", "fromLane": "2", "toLane": "2",
                                     "tl": "C", "linkIndex": "14", "linkIndex2": "7"})
ET.ElementTree(legacy).write("legacy.tll.xml", encoding="utf-8")
run(netconvert, "-s", source, "-x", "diff.con.xml", "-i", "legacy.tll.xml", "-o", "patched.net.xml")
assert get_connection("patched.net.xml").get("linkIndex2") == "7"
