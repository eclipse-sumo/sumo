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


for model, mode, prefix in (("micro", 40, ""), ("meso", 20, "meso:")):
    with open("settings.xml", "w") as settings:
        settings.write("""<viewsettings><scheme name="length">
    <edges laneEdgeMode="%s"><colorScheme name="%sby edge length" interpolated="0">
        <entry color="0,255,255" threshold="0"/>
        <entry color="255,0,255" threshold="300"/>
    </colorScheme></edges>
</scheme></viewsettings>""" % (mode, prefix))
    traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml",
                 "--gui-settings-file", "settings.xml", "--mesosim", str(model == "meso").lower()])
    try:
        # The parallel edges 1fi and 1o are 248.50 m and 488.65 m long.
        traci.gui.setBoundary(traci.gui.DEFAULT_VIEW, 110, 485, 140, 515)
        traci.gui.screenshot(traci.gui.DEFAULT_VIEW, "view.png", 256, 256)
        traci.simulationStep()
    finally:
        traci.close()

    with Image.open("view.png") as screenshot:
        pixels = screenshot.convert("RGB")
        # Sample the middle column, away from the endpoints of both edges.
        colors = [pixels.getpixel((pixels.width // 2, y)) for y in range(pixels.height)]
    assert (255, 0, 255) in colors, "Long edge lacks its configured color in " + model
    assert (0, 255, 255) in colors, "Short edge lacks its configured color in " + model
    assert colors.index((255, 0, 255)) < colors.index((0, 255, 255)), "Edge colors are reversed in " + model
    print("%s: short and long edges use their configured colors" % model)
