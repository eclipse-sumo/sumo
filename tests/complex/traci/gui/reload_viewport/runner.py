#!/usr/bin/env python
# -*- coding: utf-8 -*-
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

import math
import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def options(network):
    return ["-S", "-Q", "-n", network, "--window-size", "500,500", "--no-step-log"]


binary = sumolib.checkBinary("sumo-gui")
view = traci.gui.DEFAULT_VIEW
target = options("input_net2.net.xml")
traci.start([binary] + target)
traci.simulationStep()
center = traci.gui.getOffset(view)
zoom = traci.gui.getZoom(view)
angle = traci.gui.getAngle(view)
traci.close()

traci.start([binary] + options("input_net.net.xml"))
traci.simulationStep()
traci.gui.setOffset(view, center[0] + 1000, center[1] + 1000)
traci.gui.setZoom(view, zoom * 2)
traci.gui.setAngle(view, 45)
traci.load(target)
traci.simulationStep()
print("Centered on the new network:", all(math.isclose(a, b, abs_tol=1e-6)
                                          for a, b in zip(traci.gui.getOffset(view), center)))
print("New network zoom:", math.isclose(traci.gui.getZoom(view), zoom))
print("New network rotation:", math.isclose(traci.gui.getAngle(view), angle, abs_tol=1e-6))
traci.close()
