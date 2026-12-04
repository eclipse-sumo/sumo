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

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-04

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def report(label, start, end, departPos, arrivalPos, modes=""):
    stages = traci.simulation.findIntermodalRoute(
        start, end, modes=modes, speed=1., walkFactor=1., departPos=departPos, arrivalPos=arrivalPos)
    print(label)
    for stage in stages:
        print(stage.destStop or stage.edges[-1], f"{stage.length:.2f} m", f"{stage.travelTime:.2f} s")


net = os.path.join(os.environ["SUMO_HOME"], "tests", "complex", "traci", "bugs", "ticket4141", "input_net.net.xml")
traci.start([sumolib.checkBinary("sumo"), "-n", net, "-a", "input_additional.add.xml", "--no-step-log"] + sys.argv[1:])
report("Walk through the station", "beg2left", "beg2left2", 20, 80)
report("Walk back through the station", "beg2left2", "beg2left", 80, 20)
report("Train and access paths", "beg2left", "left2end", 20, 240, modes="public")
traci.close()
