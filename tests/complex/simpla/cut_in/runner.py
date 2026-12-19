#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2001-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import simpla  # noqa
import sumolib  # noqa
import traci  # noqa


def show_following():
    print("Leader on road:", traci.vehicle.getLeader("back", 100)[0],
          "platoon leaders:", sorted(simpla.getPlatoonLeaderIDList()))


net = os.path.join(os.environ["SUMO_HOME"], "tests", "sumo", "motorway.net.xml")
traci.start([sumolib.checkBinary("sumo"), "-n", net, "-r", "input_routes.rou.xml", "--no-step-log"])
try:
    simpla.load("simpla.cfg.xml")
    traci.simulationStep()
    traci.vehicle.setLaneChangeMode("other", 512)
    show_following()
    traci.vehicle.changeLane("other", 0, 30)
    traci.simulationStep()
    show_following()
finally:
    simpla.stop()
    traci.close()
