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

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def run(override):
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "--no-step-log",
                 "--fcd-output", "headings.xml", "--step-length", "0.5", "--meso-interpolate-pos"] + sys.argv[1:])
    try:
        traci.route.add("north", ["SC", "CN"])
        traci.vehicle.add("v", "north", departSpeed="4")
        trajectory = []
        for step in range(8):
            traci.simulationStep()
            trajectory.append((traci.vehicle.getPosition("v"), traci.vehicle.getSpeed("v"),
                               traci.vehicle.getAngle("v"), traci.vehicle.getRoute("v")))
            if override and step == 1:
                for angle in (-90, 450):
                    traci.vehicle.setAngle("v", angle)
                    print("angle", round(traci.vehicle.getAngle("v"), 3))
                try:
                    traci.vehicle.setAngle("v", float("nan"))
                except traci.TraCIException:
                    print("invalid angle rejected", round(traci.vehicle.getAngle("v"), 3))
    finally:
        traci.close()
    headings = [float(row.angle) for row in sumolib.xml.parse_fast("headings.xml", "vehicle", ["angle"])]
    return trajectory, headings


reference, original_angles = run(False)
subject, overridden_angles = run(True)
print("trajectory preserved", subject == reference)
print("vehicle moved", subject[-1][0] != subject[0][0])
print("FCD angle changes", [value for value, original in zip(overridden_angles, original_angles) if value != original])
