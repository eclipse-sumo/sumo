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

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-26

import os
import sys
import time
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

view = traci.gui.DEFAULT_VIEW
traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml",
             "--window-size", "600,400", "--no-step-log"])
try:
    traci.simulationStep()
    # larger and smaller than the view
    for size in ((900, 700), (300, 200)):
        traci.gui.screenshot(view, "sized.png", *size)
        traci.simulationStep()
        # the view keeps the new size. Once the GUI thread has handled the
        # resize, a screenshot without size is the reference image
        time.sleep(1)
        traci.gui.screenshot(view, "plain.png")
        traci.simulationStep()
        with Image.open("sized.png") as sized, Image.open("plain.png") as plain:
            diff = ImageChops.difference(sized.convert("RGB"), plain.convert("RGB"))
            print(size, "size", sized.size == plain.size == size, "same image", diff.getbbox() is None)
    # vector formats take the image size from the viewport
    traci.gui.screenshot(view, "sized.svg", 800, 600)
    traci.simulationStep()
    svg = ET.parse("sized.svg").getroot()
    print("svg", svg.get("width"), svg.get("height"))
finally:
    traci.close()
