#!/usr/bin/env python
# -*- coding: utf-8 -*-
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
# @author  Mark Colley
# @date    2026-12-05

import os
import sys

from PIL import Image

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


early = (19, 73, 151)
late = (173, 41, 83)

for model, options in [("micro", []), ("meso", ["--mesosim"])]:
    for name, settings, steps in [("elapsed", "settings.xml", (27, 35)), ("distance", "settings2.xml", (16, 27))]:
        for step, expected in zip(steps, (early, late)):
            traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-n", "input_net.net.xml",
                         "-r", "input_routes.rou.xml", "-g", settings,
                         "--window-size", "600,600", "--delay", "0", "--no-step-log"] + options)
            filename = "%s-%s-%s.png" % (model, name, step)
            try:
                traci.simulationStep(step)
                traci.gui.setZoom(traci.gui.DEFAULT_VIEW, 500)
                traci.gui.setOffset(traci.gui.DEFAULT_VIEW, *traci.vehicle.getPosition("traveller"))
                traci.gui.screenshot(traci.gui.DEFAULT_VIEW, filename, 512, 512)
                traci.simulationStep()
            finally:
                traci.close()
            with Image.open(filename) as image:
                colors = image.convert("RGB").getcolors(image.width * image.height)
                print(model, name, step, any(color == expected for count, color in colors))
