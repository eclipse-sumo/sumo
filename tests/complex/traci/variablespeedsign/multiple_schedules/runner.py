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

# @file    runner.py
# @author  Codex
# @date    2026-12-13

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml",
             "-a", "input_additional.add.xml", "--no-step-log"])
try:
    ids = traci.variablespeedsign.getIDList()
    lanes = [traci.variablespeedsign.getLanes(sign)[0] for sign in ids]
    print("Signs:", ", ".join(ids))
    for _ in range(6):
        traci.simulationStep()
        values = [traci.lane.getMaxSpeed(lane) for lane in lanes]
        print("%.0f: %s" % (traci.simulation.getTime(), ", ".join("%.1f" % speed for speed in values)))
finally:
    traci.close()
