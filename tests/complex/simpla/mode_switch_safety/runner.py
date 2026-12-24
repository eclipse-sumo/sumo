#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
# @author  Mirko Barthauer
# @date    2026-12-07

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa
import simpla  # noqa

binary = "sumo-gui"
if "nogui" in sys.argv:
    binary = "sumo"

traci.start([sumolib.checkBinary(binary), "-c", "sumo.sumocfg"])
simpla.load("simpla.cfg.xml")

check_times = {1.0, 18.5, 24.0, 36.0, 45.0}
while traci.simulation.getTime() < 50.0:
    traci.simulationStep()
    t = traci.simulation.getTime()
    if t in check_times:
        for vid in ("s1", "v1", "v2"):
            pveh = simpla._mgr._connectedVehicles.get(vid)
            if pveh is not None:
                waits = {k.name: round(v, 2) for k, v in pveh._switchWaitingTime.items() if v > 0}
                print(
                    "t=%.1f veh=%s speed=%.2f mode=%s platoon=%s waits=%s"
                    % (
                        t,
                        vid,
                        pveh.state.speed,
                        pveh.getCurrentPlatoonMode().name,
                        [m.getID() for m in pveh.getPlatoon().getVehicles()],
                        sorted(waits.items()),
                    )
                )

traci.close()
