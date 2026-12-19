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

from PIL import Image

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def is_marker(pixel):
    red, green, blue = pixel
    return red > 160 and green < 80 and blue > 160


traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-c", "sumo.sumocfg", "--window-size", "500,500"])
try:
    traci.poi.add("missing-image", 5000, 5000, (255, 0, 255, 255), layer=5,
                  imgFile="missing-poi-image.png", width=14, height=8)
    traci.gui.setBoundary("View #0", 4980, 4980, 5020, 5020)
    traci.gui.screenshot("View #0", "view.png", 256, 256)
    traci.simulationStep()
finally:
    traci.close()

with Image.open("view.png") as screenshot:
    image = screenshot.convert("RGB")
points = [(x, y) for y in range(image.height) for x in range(image.width) if is_marker(image.getpixel((x, y)))]
assert points, "Missing image marker is invisible"
xs, ys = zip(*points)
left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
cx, cy = (left + right) // 2, (top + bottom) // 2
assert right - left > bottom - top > 10
for point in ((left, cy), (right, cy), (cx, top), (cx, bottom)):
    assert is_marker(image.getpixel(point)), "An edge of the image marker is missing"
assert not is_marker(image.getpixel((cx, cy))), "Image marker should have an empty center"
print("Missing POI image rendered as an outline with the configured dimensions.")
