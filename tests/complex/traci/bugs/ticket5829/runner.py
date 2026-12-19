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
# @author  Jakob Erdmann
# @date    2026-12-07

from __future__ import print_function
from __future__ import absolute_import
import os
import sys
import warnings

warnings.simplefilter("ignore", ResourceWarning)
if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa


def try_reroute(veh_id, from_edge, to_edge, label):
    stage = traci.simulation.findRoute(from_edge, to_edge)
    print("%s findRoute(%s, %s) -> %s" % (label, from_edge, to_edge, stage.edges), flush=True)
    try:
        traci.vehicle.setRoute(veh_id, stage.edges)
        print("  setRoute(%s) -> %s" % (veh_id, traci.vehicle.getRoute(veh_id)), flush=True)
        return True
    except (traci.TraCIException, traci.FatalTraCIError) as e:
        print("  setRoute(%s) FAILED: %s" % (veh_id, e), flush=True)
        return not isinstance(e, traci.FatalTraCIError)


cmd = [
    sumolib.checkBinary("sumo"),
    "-n", "input_net2.net.xml",
    "--no-step-log",
    "--step-length", "0.2",
]
traci.start(cmd + sys.argv[1:])

traci.route.add("r0", ["SC", "CW"])
traci.vehicle.add("v1", "r0")

seen = set()
while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()
    if "v1" in traci.vehicle.getIDList():
        road = traci.vehicle.getRoadID("v1")
        if road.startswith(":") and road not in seen:
            seen.add(road)
            if road == ":C_13":
                try_reroute("v1", road, "CE", "split1_to_normal")
                try_reroute("v1", road, ":C_24", "split1_to_split2")
                try_reroute("v1", road, road, "split1_to_self")
            elif road == ":C_24":
                try_reroute("v1", road, ":W_0", "split2_to_downstream_internal")
            elif road == ":W_0":
                try_reroute("v1", road, road, "turnaround_to_self")
                try_reroute("v1", road, "CE", "turnaround_to_normal")

traci.vehicle.add("v_init", "")
if try_reroute("v_init", ":C_13", "WC", "on_init_internal"):
    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
    print("done", flush=True)
    traci.close()
