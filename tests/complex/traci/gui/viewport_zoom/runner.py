#!/usr/bin/env python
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

import math
import os
import sys
import time

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa


def width(boundary):
    return boundary[1][0] - boundary[0][0]


def check_zoom():
    view = traci.gui.DEFAULT_VIEW
    traci.gui.setZoom(view, 100)
    reference = traci.gui.getBoundary(view)
    for boundary in ((0, 0, 10, 120), (0, 0, 120, 10)):
        traci.gui.setBoundary(view, *boundary)
        before = traci.gui.getBoundary(view)
        zoom = traci.gui.getZoom(view)
        assert math.isclose(zoom, 100 * width(reference) / width(before), rel_tol=1e-8)
        traci.gui.setZoom(view, zoom)
        after = traci.gui.getBoundary(view)
        for before_point, after_point in zip(before, after):
            for a, b in zip(before_point, after_point):
                assert math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-8), (before, after)


traci.start([sumolib.checkBinary("sumo-gui"), "-n", "input_net.net.xml",
             "--window-size", "800,500", "--window-pos", "50,50",
             "--no-step-log", "--end", "100"])
traci.simulationStep()
time.sleep(1)
check_zoom()
for w, h in ((350, 700), (700, 350)):
    traci.gui.screenshot(traci.gui.DEFAULT_VIEW, "viewport.png", w, h)
    traci.simulationStep()
    check_zoom()
traci.close()
print("viewport zoom checks passed")
