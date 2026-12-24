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
# @date    2026-12-01

import os
from pathlib import Path
import sys

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
from sumolib import checkBinary  # noqa
import traci  # noqa


def record_motion():
    remaining = set(traci.vehicle.getIDList())
    records = []
    while remaining and traci.simulation.getTime() < 210:
        traci.simulationStep()
        arrived = traci.simulation.getArrivedIDList()
        positions = [(veh, traci.vehicle.getRoadID(veh), traci.vehicle.getLanePosition(veh),
                      traci.vehicle.getSpeed(veh)) for veh in sorted(traci.vehicle.getIDList())]
        records.append((tuple(sorted(arrived)), positions))
        remaining.difference_update(arrived)
    assert not remaining, remaining
    return records


fixture = sumo_home / "tests" / "sumo" / "meso" / "interpolate"
queue_case = fixture / "queue_small_jam"
options = [checkBinary("sumo"), "--mesosim", "-n", str(fixture / "net.net.xml"),
           "-r", str(queue_case / "input_routes.rou.xml"),
           "-a", str(queue_case / "input_additional2.add.xml"),
           "--no-step-log", "--no-duration-log", "--no-warnings", "--save-state.rng", "--end", "600"]
checkpoint = "queue-state.xml"

for model, mode in (("Classic", []), ("LTM", ["--meso-ltm"])):
    traci.start(options + mode)
    traci.simulationStep(20.)
    assert traci.vehicle.getIDCount() == 11
    traci.simulation.saveState(checkpoint)
    continuous = record_motion()
    traci.simulation.loadState(checkpoint)
    traci.simulationStep(40.)
    traci.simulation.loadState(checkpoint)
    reloaded = record_motion()
    traci.close()

    traci.start(options + mode + ["--load-state", checkpoint])
    fresh = record_motion()
    traci.close()
    print(model, "fresh load matches continuous simulation", fresh == continuous)
    print(model, "live reload matches fresh load", reloaded == fresh)
