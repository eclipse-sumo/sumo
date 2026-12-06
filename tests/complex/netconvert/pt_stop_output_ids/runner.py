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
# @author  Josh
# @date    2026-12-04

import os
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(os.environ["SUMO_HOME"]) / "tools"))
import sumolib  # noqa


def export(label, source=None, indexed=False):
    stops = label + ".add.xml"
    lines = label + ".ptlines.xml"
    args = [sumolib.checkBinary("netconvert"), "--osm-files", "osm.xml", "--simple-projection",
            "--ptstop-output", stops, "--ptline-output", lines, "-o", label + ".net.xml"]
    if source is not None:
        args.extend(["--ptstop-output.id-source", source])
    if indexed:
        args.append("--ptstop-output.id-index")
    result = subprocess.run(args, stdout=subprocess.DEVNULL)
    if result.returncode != 0:
        sys.exit(result.returncode)
    stops = ElementTree.parse(stops).findall("busStop")
    line_stops = ElementTree.parse(lines).findall("ptLine/busStop")
    ids = [stop.get("id") for stop in stops]
    assert ids == [stop.get("id") for stop in line_stops], label
    assert len(ids) == len(set(ids)), label
    assert stops[0].get("name") == "Central & Square"
    return ids


assert export("original") == ["2", "3", "4"]
assert export("name", "name", True) == ["Central_Square_0", "Central_Square_1", "4"]
assert export("railway", "railway:ref", True) == ["CS_0", "CS_1", "4"]
assert export("ifopt", "ref:IFOPT") == ["de:1:8:1", "de:1:8:2", "4"]
assert export("ifopt_indexed", "ref:IFOPT", True) == ["de:1:8:1_0", "de:1:8:2_0", "4"]
assert export("uic_unindexed", "uic_ref") == ["8000100", "8000100_0", "4"]
assert export("uic", "uic_ref", True) == ["8000100_0", "8000100_1", "4"]
print("Stop identifiers agree with the references in the line file for every source")
