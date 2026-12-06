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
import sys

if os.environ.get("SUMO_HOME"):
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

fixtures = Path(__file__).resolve().parents[4] / "sumo"
if not fixtures.is_dir() and os.environ.get("TEXTTEST_HOME"):
    fixtures = Path(os.environ["TEXTTEST_HOME"]) / "sumo"
traci.start([sumolib.checkBinary("sumo"), "-n", str(fixtures / "three_split.net.xml"),
             "-r", str(fixtures / "cf_model" / "collisions" / "pileup_warn" / "input_routes.rou.xml"),
             "--collision.stoptime", "10", "--collision.action", "warn", "--no-warnings", "--no-step-log"]
            + sys.argv[1:])
try:
    collision_flag = getattr(traci.constants, "STOPSTATE_COLLISION", None)
    print("STOPSTATE_COLLISION", collision_flag)
    mask = collision_flag if collision_flag is not None else 0x200
    traci.vehicle.add("scheduled", "r1", depart="80")
    traci.vehicle.setStop("scheduled", "beg", pos=35, duration=8)
    participants = set()
    stopped = set()
    resumed = set()
    ordinary_states = set()
    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
        participants.update(traci.simulation.getCollidingVehiclesIDList())
        for veh_id in traci.vehicle.getIDList():
            state = traci.vehicle.getStopState(veh_id)
            if veh_id == "scheduled":
                ordinary_states.add(state)
            if state & mask:
                assert veh_id in participants and state & 1
                stopped.add(veh_id)
            elif veh_id in stopped and state == 0:
                resumed.add(veh_id)
    print("collision participants", len(participants))
    print("collision stops identified", len(stopped))
    print("collision stops cleared", len(resumed))
    print("scheduled vehicle states", sorted(ordinary_states))
finally:
    traci.close()
