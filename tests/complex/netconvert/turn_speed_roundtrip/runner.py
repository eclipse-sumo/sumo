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
import subprocess
import sys
from xml.etree import ElementTree

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa


def convert(output, *args):
    subprocess.run([sumolib.checkBinary("netconvert"), "-o", output, "--xml-validation.net", "always",
                    "--junctions.limit-turn-speed.warn.turn", "100", *args], stdout=subprocess.DEVNULL, check=True)
    return ElementTree.parse(output).getroot()


def speeds(network):
    return [lane.get("speed") for lane in network.findall("edge[@function='internal']/lane")]


road_angle = "--junctions.limit-turn-speed.min-angle"
rail_angle = "--junctions.limit-turn-speed.min-angle.railway"
built = convert("configured.net.xml", "-n", "input_nodes.nod.xml", "-e", "input_edges.edg.xml",
                road_angle, "2.34567", rail_angle, "11.23456")
reloaded = convert("reloaded.net.xml", "-s", "configured.net.xml")
road_override = convert("road.net.xml", "-s", "configured.net.xml", road_angle, "180")
rail_override = convert("rail.net.xml", "-s", "configured.net.xml", rail_angle, "180")
print("Stored angles:", built.get("limitTurnSpeedMinAngle"), built.get("limitTurnSpeedMinAngleRailway"))
print("Built speeds:", *speeds(built))
print("Reloaded speeds:", *speeds(reloaded))
print("Road override:", *speeds(road_override))
print("Rail override:", *speeds(rail_override))
