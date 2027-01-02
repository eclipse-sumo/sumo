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
import subprocess
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


sumo = sumolib.checkBinary("sumo")
traci.start([sumo], stdout=subprocess.DEVNULL)
try:
    print("Connected before loading a network:", traci.getVersion()[0] > 0)
    for net in ("input_net.net.xml", "input_net2.net.xml"):
        traci.load(["-n", net, "--no-step-log"])
        traci.simulationStep()
        print(net, "lanes:", len(traci.lane.getIDList()), "time:", traci.simulation.getTime())
finally:
    traci.close()

traci.start([sumo], stdout=subprocess.DEVNULL)
traci.close()
print("Closed a connection without loading a network")
