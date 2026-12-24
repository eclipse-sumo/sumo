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

import math
import os
import sys
import time
from pathlib import Path
from xml.etree import ElementTree

root = Path(__file__).resolve().parents[5]
sys.path.append(os.path.join(os.environ.get("SUMO_HOME", root), "tools"))
import sumolib  # noqa
import traci  # noqa


def start_gui(network, *options):
    traci.start([sumolib.checkBinary("sumo-gui"), "-n", str(network),
                 "-S", "-Q", "--delay", "1", "--window-size", "500,500",
                 "--no-step-log", "--no-duration-log", *options],
                stdout=sys.stdout)


def check_center(view, position, mode):
    deadline = time.monotonic() + 3
    offset = traci.gui.getOffset(view)
    while math.dist(offset, position) > 0.01 and time.monotonic() < deadline:
        time.sleep(0.02)
        offset = traci.gui.getOffset(view)
    assert math.dist(offset, position) <= 0.01, f"{mode} camera {offset!r}, vehicle {position!r}"
    print(mode, "tracked vehicle and centered view")


def check_tracking(network, mode, *options, displayed=None):
    start_gui(network, *options)
    view = traci.gui.DEFAULT_VIEW
    try:
        traci.route.add("route", ["0/0to1/0"])
        traci.vehicle.add("ego", "route", departSpeed="10")
        traci.simulationStep(4)
        traci.gui.trackVehicle(view, "ego")
        tracked = traci.gui.getTrackedVehicle(view)
        assert tracked == "ego", f"{mode} tracked vehicle {tracked!r}"
        traci.simulationStep()
        position = displayed or traci.vehicle.getPosition("ego")
        check_center(view, position, mode)
        return position
    finally:
        traci.gui.trackVehicle(view, "")
        traci.close()


def check_internal_tracking(network):
    net = sumolib.net.readNet(str(network), withInternal=True)
    start_gui(network, "--mesosim", "--meso-edgelength", "25", "--meso-junction-control",
              "--meso-interpolate-pos", "true", "--step-length", "0.5")
    view = traci.gui.DEFAULT_VIEW
    veh_id = "ego"
    try:
        traci.route.add("route", ["EC", "CW"])
        traci.vehicle.add(veh_id, "route", departPos="free", departSpeed="10")
        traci.simulationStep(45)
        traci.gui.trackVehicle(view, veh_id)
        assert traci.gui.getTrackedVehicle(view) == veh_id
        traci.simulationStep()

        # The state records the physical segment, while getRoadID reports the route edge.
        traci.simulation.saveState("tracking-state.xml")
        queue = traci.vehicle.getLaneIndex(veh_id)
        state = ElementTree.parse("tracking-state.xml")
        segment = next(seg for seg in state.findall(".//segment")
                       if seg.get("id").startswith(":") and len(seg) > queue
                       and veh_id in seg[queue].get("value", "").split())
        edge_id = segment.get("id").rsplit(":", 1)[0]
        lane = net.getEdge(edge_id).getLane(queue)
        shape = lane.getShape()
        offset = traci.vehicle.getLanePosition(veh_id) * sumolib.geomhelper.polyLength(shape) / lane.getLength()
        check_center(view, sumolib.geomhelper.positionAtShapeOffset(shape, offset), "mesoscopic internal lane")
    finally:
        traci.gui.trackVehicle(view, "")
        traci.close()


meso_tests = root / "tests" / "sumo" / "meso"
network = meso_tests / "interpolate" / "net.net.xml"
check_tracking(network, "microscopic")
displayed = check_tracking(network, "mesoscopic with interpolation",
                           "--mesosim", "--meso-edgelength", "100", "--meso-interpolate-pos", "true")
# The GUI draws interpolated positions even if TraCI reports the start of the segment.
check_tracking(network, "mesoscopic without interpolation",
               "--mesosim", "--meso-edgelength", "100", "--meso-interpolate-pos", "false", displayed=displayed)
check_internal_tracking(meso_tests / "junction_control" / "tlsPenalty_minorPenalty" / "net.net.xml")
