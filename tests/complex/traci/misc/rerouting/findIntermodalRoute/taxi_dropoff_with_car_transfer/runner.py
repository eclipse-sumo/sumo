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
from pathlib import Path

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
import sumolib  # noqa
import traci  # noqa

base = sumo_home / "tests" / "duarouter" / "person" / "personTrip"
cmd = [sumolib.checkBinary("sumo"), "-n", str(base / "input_net2.net.xml"),
       "-a", str(base / "input_additional.add.xml"), "--no-step-log",
       "--persontrip.transfer.walk-taxi", "ptStops",
       "--persontrip.transfer.taxi-walk", "ptStops"] + sys.argv[1:]
for transfer in ("parkingAreas", "ptStops"):
    print("Private vehicle transfer at", transfer)
    traci.start(cmd + ["--persontrip.transfer.car-walk", transfer])
    for mode in ("taxi", "car"):
        stages = traci.simulation.findIntermodalRoute("A0B0", "A1B1", modes=mode,
                                                     departPos=800, arrivalPos=100)
        print(mode, [(stage.edges, stage.destStop, round(stage.arrivalPos, 2)) for stage in stages])
    traci.close()
