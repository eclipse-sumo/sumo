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
from pathlib import Path
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def report(label):
    route = traci.simulation.findRoute("beg", "end", routingMode=traci.constants.ROUTING_MODE_AGGREGATED)
    print(f"{label} at {traci.simulation.getTime():.0f}: {route.travelTime:.2f}")


# The test network belongs to the checkout, including when SUMO runs from a wheel.
net = str(Path(__file__).resolve().parents[4] / "state" / "net.net.xml")
weights = os.path.join(os.path.dirname(__file__), "input_weights.xml")
cmd = [sumolib.checkBinary("sumo"), "-n", net, "--no-step-log",
       "--device.rerouting.adaptation-interval", "0", "--device.rerouting.init-with-loaded-weights",
       "--weight-files", weights] + sys.argv[1:]
traci.start(cmd + ["--begin", "5"])
report("Initial route cost")
traci.simulationStep(15)
report("Checkpoint route cost")
traci.simulation.saveState("checkpoint.xml")
traci.simulationStep(25)
traci.simulation.loadState("checkpoint.xml")
report("Quick reload route cost")
traci.close()

traci.start(cmd + ["--begin", "15", "--load-state", "checkpoint.xml"])
report("Startup reload route cost")
traci.close()
