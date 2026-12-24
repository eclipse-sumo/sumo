#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
# @author  Jakob Erdmann
# @date    2026-12-16

import os
import sys

from PIL import Image

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

colors = ((19, 73, 151), (173, 41, 83))
view = traci.gui.DEFAULT_VIEW
for additional in ("input_additional.add.xml", "input_additional2.add.xml"):
    traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml",
                 "-a", additional, "-g", "settings.xml", "--window-size", "600,600",
                 "--delay", "0", "--no-step-log"])
    try:
        traci.simulationStep()
        traci.gui.setBoundary(view, 400, 490, 600, 610)
        for scheme in ("hidden", "names", "selected"):
            traci.gui.setSchema(view, scheme)
            for label, objID, objType in (("none", None, None), ("poi", "poi", "poi"),
                                          ("both", "poly", "polygon"), ("poly", "poi", "poi")):
                if objID is not None:
                    traci.gui.toggleSelection(objID, objType)
                traci.gui.screenshot(view, "out.png", 512, 512)
                traci.simulationStep()
                with Image.open("out.png") as image:
                    found = {color for count, color in image.convert("RGB").getcolors(image.width * image.height)}
                    print(additional, scheme, label, *(color in found for color in colors))
            traci.gui.toggleSelection("poly", "polygon")
    finally:
        traci.close()
