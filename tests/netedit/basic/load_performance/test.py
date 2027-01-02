#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2009-2026 German Aerospace Center (DLR) and others.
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
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.append(os.path.join(os.environ.get("SUMO_HOME", "."), "tools"))

import sumolib  # noqa


GRID_SIZE = 20
GRID_LENGTH = 120
NETWORK = "load.net.xml"
ADDITIONALS = "load.add.xml"
ACTIONS = "close.py"
MESSAGE_LOG = Path("netedit-load.log")
ERROR_LOG = Path("netedit-errors.log")


def write_inputs():
    subprocess.run([sumolib.checkBinary("netgenerate"), "--grid", "--grid.number", str(GRID_SIZE),
                    "--grid.length", str(GRID_LENGTH), "--no-turnarounds", "--seed", "42", "-o", NETWORK],
                   check=True, stdout=subprocess.DEVNULL)
    net = ET.parse(NETWORK)
    additionals = ET.Element("additional")
    edges = stops = polygons = 0
    for edge in net.findall("edge"):
        if edge.get("function") == "internal":
            continue
        lane = edge.find("lane").get("id")
        edges += 1
        for pos in range(10, 110, 10):
            ET.SubElement(additionals, "busStop", id=f"stop{stops}", lane=lane,
                          startPos=str(pos), endPos=str(pos + 5))
            stops += 1
    for row in range(GRID_SIZE):
        for col in range(GRID_SIZE):
            for offset in range(0, GRID_LENGTH, 5):
                x, y = col * GRID_LENGTH + offset, row * GRID_LENGTH + offset
                ET.SubElement(additionals, "poly", id=f"poly{polygons}", color="red", fill="true",
                              shape=f"{x},{y} {x + 3},{y} {x + 3},{y + 3} {x},{y + 3}")
                polygons += 1
    ET.ElementTree(additionals).write(ADDITIONALS, encoding="utf-8", xml_declaration=True)
    Path(ACTIONS).write_text('netedit.saveExistentFile("additionals")\n'
                             'netedit.quit(neteditProcess)\n', encoding="utf-8")
    return edges, stops, polygons


def check_load(edges, stops, polygons):
    command = [sumolib.checkBinary("netedit"), "--sumo-net-file", NETWORK, "--additional-files", ADDITIONALS,
               "--test-file", ACTIONS, "--message-log", str(MESSAGE_LOG), "--error-log", str(ERROR_LOG),
               "--gui-testing-debug", "--window-size", "1000,800", "--force-saving"]
    result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=60)
    messages = MESSAGE_LOG.read_text(encoding="utf-8") if MESSAGE_LOG.exists() else ""
    errors = ERROR_LOG.read_text(encoding="utf-8") if ERROR_LOG.exists() else ""
    if (result.returncode or f"{edges} edges loaded." not in messages or "Additionals saved." not in messages
            or "TestFunctions: Netedit closed successfully" not in result.stdout or "Error:" in errors):
        sys.exit(result.stdout + result.stderr + messages + errors)
    saved = ET.parse(ADDITIONALS)
    saved_stops, saved_polygons = len(saved.findall("busStop")), len(saved.findall("poly"))
    if (saved_stops, saved_polygons) != (stops, polygons):
        sys.exit(f"Expected {stops} bus stops and {polygons} polygons. "
                 f"Netedit saved {saved_stops} bus stops and {saved_polygons} polygons.")


if __name__ == "__main__":
    edge_count, stop_count, polygon_count = write_inputs()
    check_load(edge_count, stop_count, polygon_count)
    print(f"Netedit loaded {edge_count} edges, {stop_count} bus stops and {polygon_count} polygons.")
