#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2010-2026 German Aerospace Center (DLR) and others.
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

import os
from pathlib import Path
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def itineraries(offset):
    result = []
    for traveler in ("DEFAULT_PEDTYPE", "busRider"):
        # The same physical stop permits the bus rider and denies the pedestrian.
        for origin, position, dest, stop in (("SC", 40, "NC", "C"),
                                             ("SC", 40, "CN", "B"),
                                             ("CN", 35, "NC", "C")):
            stages = traci.simulation.findIntermodalRoute(
                origin, dest, "public", depart=2 - offset, departPos=position,
                speed=0.1, pType=traveler, destStop=stop)
            rides = [(s.intended, s.depart + offset, s.destStop)
                     for s in stages if s.type == traci.constants.STAGE_DRIVING]
            result.append((traveler, origin, stop, rides))
    return result


network = Path(__file__).resolve().parents[4] / "bugs" / "ticket4432" / "input_net.net.xml"
cmd = [sumolib.checkBinary("sumo"), "-n", str(network), "-a", "input_additional.add.xml",
       "--route-steps", "0", "--no-step-log"]
snapshot = "partial_pt_route.save.xml"
for meso in (False, True):
    mode = cmd + (["--mesosim"] if meso else [])
    print("mesoscopic" if meso else "microscopic")
    traci.start(mode + ["-r", "input_routes.rou.xml"], numRetries=1)
    try:
        traci.simulationStep()
        before = itineraries(0)
        traci.simulation.saveState(snapshot)
    finally:
        traci.close()
    for traveler, origin, stop, rides in before:
        print(traveler, origin, stop, rides)
    traci.start(mode + ["--load-state", snapshot, "--load-state.offset", "1"], numRetries=1)
    try:
        after = itineraries(1)
        assert after == before, (before, after)
    finally:
        traci.close()
