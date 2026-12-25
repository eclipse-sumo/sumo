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
# @author  Mark Colley
# @date    2026-12-11

import gzip
import os
from pathlib import Path
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"),
             "-n", "input_net.net.xml",
             "-r", "input_routes.rou.xml",
             "-a", "input_additional.add.xml",
             "--fcd-output", "live-fcd.xml",
             "--output.flush",
             "--no-step-log"] + sys.argv[1:])
fcd = Path("live-fcd.xml")
detector = "live-loop.xml.gz"
try:
    traci.simulationStep()
    print("First FCD step written:", "</timestep>" in fcd.read_text(encoding="utf-8"))
    with gzip.open(detector, "rt", encoding="utf-8") as stream:
        print("Detector interval before completion:", "<interval " in stream.read())
    traci.simulationStep()
    with gzip.open(detector, "rt", encoding="utf-8") as stream:
        print("Completed detector interval written:", '<interval begin="0.00" end="2.00"' in stream.read())
    size = os.path.getsize(detector)
    traci.simulationStep()
    print("Detector file unchanged without new data:", os.path.getsize(detector) == size)
finally:
    traci.close()
