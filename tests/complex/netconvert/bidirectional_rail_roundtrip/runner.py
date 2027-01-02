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
# @date    2026-11-30

import os
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib


def convert(output, options):
    subprocess.run(
        [netconvert, "--no-internal-links", "--no-turnarounds", "-o", output, *options],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    root = ElementTree.parse(output)
    forward = root.find("edge[@id='s']")
    reverse = root.find("edge[@id='-s']")
    assert forward.get("bidi") == "-s"
    assert reverse.get("bidi") == "s"
    requests = [entry.attrib for entry in root.findall("junction[@id='J']/request")]
    link = root.find("connection[@from='in'][@to='s']")
    return link.get("state"), requests


fixtures = Path(__file__).resolve().parent
netconvert = sumolib.checkBinary("netconvert")
plain = []
for flag, suffix in (("-n", "nod"), ("-e", "edg"), ("-x", "con"), ("-t", "typ")):
    plain.extend((flag, str(fixtures / f"input_plain.{suffix}.xml")))
for mode, options in (("priority", []), ("traffic light", ["--tls.set", "J"])):
    state, requests = convert("built.net.xml", plain + options)
    reloaded_state, reloaded_requests = convert(
        "reloaded.net.xml", ["-s", "built.net.xml"]
    )
    assert reloaded_requests == requests
    print(mode, state, reloaded_state)
