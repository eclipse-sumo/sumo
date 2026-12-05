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


def check_colors(meso, settings, expected):
    traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml",
                 "--gui-settings-file", settings, "--mesosim", str(meso).lower(), "--meso-edgelength", "10"])
    try:
        # The two edges have opposite headings.
        for edge in ("1fi", "1o"):
            traci.route.add(edge, [edge])
            length = traci.lane.getLength(edge + "_0")
            traci.vehicle.add(edge, edge, departPos=str(125 if edge == "1fi" else length - 125))
        traci.simulationStep()
        for edge, heading in (("1fi", 90), ("1o", 270)):
            assert abs(traci.vehicle.getAngle(edge) - heading) < 1
        xs, ys = zip(*(traci.vehicle.getPosition(edge) for edge in ("1fi", "1o")))
        traci.gui.setBoundary(traci.gui.DEFAULT_VIEW, min(xs) - 25, min(ys) - 25, max(xs) + 25, max(ys) + 25)
        traci.gui.screenshot(traci.gui.DEFAULT_VIEW, "view.png", 512, 512)
        traci.simulationStep()
    finally:
        traci.close()

    with Image.open("view.png") as screenshot:
        image = screenshot.convert("RGB")
    # The westbound road lies north of the eastbound road.
    for top, color in ((0, expected[1]), (image.height // 2, expected[0])):
        region = image.crop((0, top, image.width, top + image.height // 2))
        colors = region.getcolors(region.width * region.height)
        # The interpolated color may differ by one channel unit after rounding.
        assert any(all(abs(a - b) <= 1 for a, b in zip(rgb, color)) for _, rgb in colors), color



for meso in (False, True):
    check_colors(meso, "settings.xml", ((0, 255, 255), (255, 0, 255)))
    print("%s vehicles use both configured heading colors" % ("meso" if meso else "micro"))
check_colors(False, "legacy.xml", ((128, 255, 0), (128, 0, 255)))
print("A legacy saved scheme retains the default heading colors")
