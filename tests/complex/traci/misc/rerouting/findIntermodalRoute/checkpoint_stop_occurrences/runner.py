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
from subprocess import DEVNULL
import sys
from xml.etree import ElementTree

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def run(mode, load):
    test = Path(__file__).resolve()
    network = test.parents[4] / "bugs" / "ticket4432" / "input_net.net.xml"
    stops = test.parents[1] / "partial_pt_route_bounds" / "input_additional.add.xml"
    phase = "loaded" if load else "original"
    stop_output = f"{mode}-{phase}-stops.xml"
    state = f"{mode}-before-departure.xml"
    command = [sumolib.checkBinary("sumo"), "-n", str(network), "-a", str(stops),
               "--route-steps", "0", "--no-step-log", "--stop-output", stop_output,
               "--save-state.rng", "true", "--seed", "41"]
    if mode == "meso":
        command += ["--mesosim"]
    command += ["--load-state", state] if load else ["-r", "input_routes.rou.xml"]

    trajectory = {"trimmed": [], "intentional": []}
    arrived = {}
    traci.start(command, stdout=DEVNULL, numRetries=1)
    try:
        if not load:
            traci.simulationStep()
            traci.simulation.saveState(state)
        while len(arrived) < len(trajectory) and traci.simulation.getTime() < 600:
            traci.simulationStep()
            now = traci.simulation.getTime()
            for vehicle in traci.vehicle.getIDList():
                trajectory[vehicle].append((now, traci.vehicle.getRouteIndex(vehicle),
                                            traci.vehicle.getRoadID(vehicle)))
            for vehicle in traci.simulation.getArrivedIDList():
                arrived[vehicle] = now
    finally:
        traci.close()

    occurrences = []
    for stop in ElementTree.parse(stop_output).findall("stopinfo"):
        edge = stop.get("edge") or stop.get("lane").rsplit("_", 1)[0]
        start, end = float(stop.get("started")), float(stop.get("ended"))
        positions = {pos for time, pos, road in trajectory[stop.get("id")]
                     if start <= time <= end and road == edge}
        occurrences.append((stop.get("id"), stop.get("busStop"), sorted(positions)))
    return occurrences, arrived


expected = [("trimmed", "A_up", [4]), ("trimmed", "B_up", [5]),
            ("intentional", "A_up", [8]), ("intentional", "B_up", [9])]
for mode in ("micro", "meso"):
    original = run(mode, False)
    loaded = run(mode, True)
    assert original[0] == expected and len(original[1]) == 2, original
    assert loaded == original, (loaded, original)
    print(mode, "physical stop occurrences", loaded[0])
