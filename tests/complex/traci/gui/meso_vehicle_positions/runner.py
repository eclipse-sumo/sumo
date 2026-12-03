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
# @author  Mark Colley
# @date    2026-12-03


import os
import sys

from PIL import Image, ImageChops

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def take_snapshot(interpolate):
    screenshot = "vehicles_%s.png" % interpolate
    traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q",
                 "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
                 "--mesosim", "--meso-interpolate-pos", str(interpolate).lower(),
                 "--window-size", "500,500", "--window-pos", "50,50",
                 "--no-step-log", "--no-duration-log"])
    try:
        traci.simulationStep(3)
        positions = [traci.vehicle.getLanePosition(vehicle) for vehicle in ("lead", "follower")]
        view = traci.gui.DEFAULT_VIEW
        traci.gui.setSchema(view, "standard")
        traci.gui.setBoundary(view, 945, 475, 1005, 525)
        traci.gui.screenshot(view, screenshot, 500, 500)
        traci.simulationStep()
    finally:
        traci.close()

    with Image.open(screenshot) as image:
        return positions, image.convert("RGB")


off_positions, off_image = take_snapshot(False)
on_positions, on_image = take_snapshot(True)
print("Non-interpolated simulation positions use the segment start:", off_positions == [0, 0])
print("Interpolated simulation positions are separated:", on_positions[0] > on_positions[1] > 0)
colors = {color for _, color in on_image.getcolors(on_image.width * on_image.height)}
print("Both vehicles appear in the screenshot:", (255, 0, 0) in colors and (0, 0, 255) in colors)
print("Vehicle drawing is independent of the output option:",
      ImageChops.difference(off_image, on_image).getbbox() is None)
