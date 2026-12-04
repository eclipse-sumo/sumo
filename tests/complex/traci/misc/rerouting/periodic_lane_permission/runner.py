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
import subprocess
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

subprocess.run([
    sumolib.checkBinary("netconvert"),
    "--node-files", "input_nodes.nod.xml",
    "--edge-files", "input_edges.edg.xml",
    "--connection-files", "input_connections.con.xml",
    "--no-internal-links", "--output-file", "generated.net.xml",
], check=True, stdout=subprocess.DEVNULL)
traci.start([
    sumolib.checkBinary("sumo"),
    "--net-file", "generated.net.xml", "--route-files", "input_routes.rou.xml",
    "--routing-algorithm", "dijkstra", "--device.rerouting.probability", "1",
    "--device.rerouting.period", "1", "--device.rerouting.pre-period", "0",
    "--device.rerouting.adaptation-interval", "300",
    "--device.rerouting.threshold.factor", "10",
    "--no-step-log", "--duration-log.disable",
] + sys.argv[1:], stdout=subprocess.DEVNULL)
try:
    traci.simulationStep()
    print(*traci.vehicle.getRoute("case"))
    traci.lane.setDisallowed("origin_0", ["passenger"])
    for _ in range(4):
        traci.simulationStep()
    print(*traci.vehicle.getRoute("case"))
finally:
    traci.close()
