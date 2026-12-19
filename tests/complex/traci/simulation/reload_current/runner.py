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
import sumolib  # noqa
import traci  # noqa


def check_reload():
    traci.simulationStep(traci.simulation.getTime() + traci.simulation.getDeltaT())
    print("Before reload:", traci.simulation.getTime())
    traci.load([])
    print("After reload:", traci.simulation.getTime())
    traci.simulationStep(traci.simulation.getTime() + traci.simulation.getDeltaT())
    print("Next step:", traci.simulation.getTime())


common = ["-n", "input_net.net.xml", "--no-step-log"]
traci.start([sumolib.checkBinary("sumo")] + common + ["--begin", "7", "--step-length", "2"])
try:
    check_reload()
    traci.load(common + ["--begin", "20", "--step-length", "0.5"])
    check_reload()
finally:
    traci.close()
