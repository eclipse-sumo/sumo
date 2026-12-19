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

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


def check_positions(interpolate):
    traci.start([sumolib.checkBinary("sumo"),
                 "-n", "input_net3.net.xml",
                 "-r", "input_routes.rou.xml",
                 "--mesosim",
                 "--meso-edgelength", "100",
                 "--meso-interpolate-pos", str(interpolate).lower(),
                 "--no-step-log",
                 "--duration-log.disable"])
    try:
        segments = []
        coordinates = []
        lane_positions = []
        for _ in range(3):
            traci.simulationStep()
            segments.append(traci.vehicle.getSegmentID("v"))
            coordinates.append(traci.vehicle.getPosition("v")[0])
            lane_positions.append(traci.vehicle.getLanePosition("v"))
    finally:
        traci.close()

    assert segments[0] and len(set(segments)) == 1, segments
    if interpolate:
        assert 0 < coordinates[0] < coordinates[1] < coordinates[2], coordinates
        assert 0 < lane_positions[0] < lane_positions[1] < lane_positions[2], lane_positions
        print("Interpolated Cartesian and lane positions advance within the same segment.")
    else:
        assert coordinates == [0, 0, 0], coordinates
        assert lane_positions == [0, 0, 0], lane_positions
        print("Without interpolation both positions stay at the segment start.")


check_positions(False)
check_positions(True)
