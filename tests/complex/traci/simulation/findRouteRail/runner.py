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
# @date    2026-12-03

import os
from pathlib import Path
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

network = (
    Path(__file__).resolve().parents[4]
    / "duarouter" / "trips" / "rail" / "reversal_detour" / "input_net.net.xml"
)
traci.start([sumolib.checkBinary("sumo"), "-n", str(network), "-r", "input_routes.rou.xml",
             "--no-step-log", "--no-duration-log"] + sys.argv[1:])
default = traci.constants.ROUTING_MODE_DEFAULT
aggregated = traci.constants.ROUTING_MODE_AGGREGATED
print("findRoute default:", " ".join(traci.simulation.findRoute("a", "-a2", "train", routingMode=default).edges))
print("findRoute aggregated:", " ".join(traci.simulation.findRoute("a", "-a2", "train", routingMode=aggregated).edges))

traci.route.add("start", ["a"])
traci.vehicle.add("train", "start", "train")
traci.vehicle.changeTarget("train", "-a2")
print("changeTarget default:", " ".join(traci.vehicle.getRoute("train")))

# A weight assigned to this train must select the detour in default mode.
traci.vehicle.setAdaptedTraveltime("train", "d", 1500)
traci.vehicle.rerouteTraveltime("train", currentTravelTimes=False)
print("rerouteTraveltime default with individual weight:", " ".join(traci.vehicle.getRoute("train")))

traci.vehicle.setAdaptedTraveltime("train", "d")
traci.vehicle.rerouteTraveltime("train", currentTravelTimes=False)
print("rerouteTraveltime default after clearing weight:", " ".join(traci.vehicle.getRoute("train")))

# A global weight must affect route queries only in the mode that reads it.
traci.edge.adaptTraveltime("d", 1500)
for name, mode in (("default", default), ("aggregated", aggregated)):
    stage = traci.simulation.findRoute("a", "-a2", "train", routingMode=mode)
    print("findRoute %s with global weight:" % name, " ".join(stage.edges))
traci.close()
