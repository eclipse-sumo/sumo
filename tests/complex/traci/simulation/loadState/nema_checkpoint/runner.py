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


import os
from pathlib import Path
from shutil import copyfile
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


# The test fixtures belong to the checkout, including when SUMO runs from a wheel.
scenario = Path(__file__).resolve().parents[5] / "sumo" / "tls" / "NEMA" / "TS2"
input_dir = Path("nema-input")
input_dir.mkdir(exist_ok=True)
additionals = ("input_additional.add.xml", "input_additional2.add.xml")
for name in additionals:
    copyfile(scenario / name, input_dir / name)
command = [sumolib.checkBinary("sumo"), "-n", str(scenario / "net.net.xml"),
           "-a", ",".join(str(input_dir / name) for name in additionals), "--no-warnings",
           "--no-step-log", "--no-duration-log", "--save-state.rng", "--save-state.precision", "9"] + sys.argv[1:]


def signal_states(start, end, controlled):
    states = []
    for time in range(start, end):
        if controlled:
            for index in range(1, 9):
                traci.lanearea.overrideVehicleNumber("Detector_%s" % index, int((time // 9 + index) % 3 == 0))
        traci.simulationStep(time)
        states.append(traci.trafficlight.getRedYellowGreenState("0"))
    return states


for controlled in (False, True):
    options = command if controlled else command + ["-r", str(scenario / "input_routes.rou.xml")]
    end = 201 if controlled else 241
    print("Controlled detector inputs" if controlled else "Simulated traffic")
    traci.start(options)
    if controlled:
        signal_states(1, 121, controlled)
    else:
        traci.simulationStep(120)
    print("Checkpoint program", traci.trafficlight.getProgram("0"))
    traci.simulation.saveState("nema-state.xml")
    expected = signal_states(121, end, controlled)
    print("Uninterrupted controller switches states", len(set(expected)) > 1)
    traci.simulation.loadState("nema-state.xml")
    quick = signal_states(121, end, controlled)
    print("Quick reload reproduces signal states" if controlled else "Quick reload switches states",
          quick == expected if controlled else len(set(quick)) > 1)
    traci.close()

    traci.start(options + ["--load-state", "nema-state.xml"])
    print("Startup reload reproduces signal states", signal_states(121, end, controlled) == expected)
    traci.close()
