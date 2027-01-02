#!/usr/bin/env python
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
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa
from traci import constants as tc  # noqa

if "--mesosim" in sys.argv:
    sys.exit()

cases = (
    ("adjacent", (("b_0", tc.MOVE_NORMAL), ("c_0", tc.MOVE_NORMAL))),
    ("forward", (("c_0", tc.MOVE_NORMAL),)),
    ("teleport", (("c_0", tc.MOVE_TELEPORT),)),
    ("backward", (("c_0", tc.MOVE_TELEPORT), ("a_0", tc.MOVE_NORMAL))),
)

# Generate input_net2.net.xml using the shared constraint network.
# netconvert -s ../input_net.net.xml --plain-output-prefix plain
# netconvert -n plain.nod.xml -e plain.edg.xml -x plain.con.xml -i plain.tll.xml -o input_net2.net.xml
for network in ("input_net.net.xml", "input_net2.net.xml"):
    options = ["-n", network, "-a", "input_additional.add.xml", "-r", "input_routes.rou.xml",
               "--no-step-log"] + sys.argv[1:]
    traci.start([sumolib.checkBinary("sumo")] + options)
    try:
        for index, (name, moves) in enumerate(cases):
            if index:
                traci.load(options)
            traci.simulationStep()
            before = traci.trafficlight.getConstraints("D", "t2")[0].mustWait
            for lane, reason in moves:
                traci.vehicle.moveTo("t0", lane, 10, reason)
            after = traci.trafficlight.getConstraints("D", "t2")[0].mustWait
            print(network, name, before, after)
    finally:
        traci.close()
