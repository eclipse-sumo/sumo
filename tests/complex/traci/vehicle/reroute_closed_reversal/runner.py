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

cases = (
    ("control", ""),
    ("forward", '<closingReroute id="e"/>'),
    ("reverse", '<closingReroute id="-e"/>'),
    ("temporary", '<closingReroute id="-e" until="180"/>'),
    ("opening_forward", '<closingReroute id="e" until="60"/>'),
    ("opening_reverse", '<closingReroute id="-e" until="60"/>'),
    ("cleared", '<closingReroute id="-e" until="1"/>'),
    ("permitted", '<closingReroute id="-e" allow="rail"/>'),
)

# Network reused from tests/duarouter/trips/rail/reversal_detour.
options = ["-n", "input_net.net.xml", "-r", "input_routes.rou.xml", "-a", "closure.add.xml",
           "--no-step-log", "--railsignal.max-block-length", "25000"] + sys.argv[1:]
for index, (name, closure) in enumerate(cases):
    with open("closure.add.xml", "w") as additional:
        additional.write("<additional>")
        if closure:
            additional.write('<rerouter id="closure" edges="a"><interval begin="0" end="300">')
            additional.write(closure)
            additional.write("</interval></rerouter>")
        additional.write("</additional>")
    if index == 0:
        traci.start([sumolib.checkBinary("sumo")] + options)
    else:
        traci.load(options)
    traci.simulationStep()
    print(name, " ".join(traci.vehicle.getRoute("train")))
traci.close()
