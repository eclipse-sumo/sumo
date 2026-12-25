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
import time

from PIL import Image

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


WIDTH, HEIGHT = 14, 8
PIXELS_PER_METER = 256 / 40


def is_marker(pixel):
    red, green, blue = pixel
    return red > 160 and green < 80 and blue > 160


def get_marker(image):
    points = [(x, y) for y in range(image.height) for x in range(image.width) if is_marker(image.getpixel((x, y)))]
    if not points:
        return None
    xs, ys = zip(*points)
    return min(xs), max(xs), min(ys), max(ys)


def has_configured_size(marker):
    left, right, top, bottom = marker
    return (abs(right - left - WIDTH * PIXELS_PER_METER) <= 2 and
            abs(bottom - top - HEIGHT * PIXELS_PER_METER) <= 2)


traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-c", "sumo.sumocfg", "--window-size", "500,500"])
try:
    traci.poi.add("missing-image", 5000, 5000, (255, 0, 255, 255), layer=5,
                  imgFile="missing-poi-image.png", width=WIDTH, height=HEIGHT)
    traci.gui.setBoundary("View #0", 4980, 4980, 5020, 5020)
    # the image is distorted until the GUI has processed the resize events of the window and the screenshot
    for _ in range(20):
        traci.gui.screenshot("View #0", "view.png", 256, 256)
        traci.simulationStep()
        with Image.open("view.png") as screenshot:
            image = screenshot.convert("RGB")
        marker = get_marker(image)
        if marker and has_configured_size(marker):
            break
        time.sleep(0.2)
finally:
    traci.close()

assert marker, "Missing image marker is invisible"
assert has_configured_size(marker), "Image marker has the wrong size"
left, right, top, bottom = marker
cx, cy = (left + right) // 2, (top + bottom) // 2
for point in ((left, cy), (right, cy), (cx, top), (cx, bottom)):
    assert is_marker(image.getpixel(point)), "An edge of the image marker is missing"
assert not is_marker(image.getpixel((cx, cy))), "Image marker should have an empty center"
print("Missing POI image rendered as an outline with the configured dimensions.")
