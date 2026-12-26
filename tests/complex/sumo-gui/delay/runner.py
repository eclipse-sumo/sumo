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
# @author  Mark Colley
# @date    2026-12-26

"""
Checks that a sumo-gui simulation does not run faster than the delay allows.
The delay is given in milliseconds per simulated second.
Here the delay per step is below one millisecond.
"""

from __future__ import absolute_import
from __future__ import print_function
import os
import sys
import time

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

# step length in seconds
STEPLENGTH = 0.001
DELAY = 999
# simulated seconds, expected wall clock time is about 4s
SIMTIME = 4

traci.start([sumolib.checkBinary("sumo-gui"), "-n", "input_net.net.xml", "-S", "-Q", "--no-step-log",
             "--step-length", str(STEPLENGTH), "--delay", str(DELAY)])
traci.simulationStep(STEPLENGTH)
begin = time.time()
traci.simulationStep(STEPLENGTH + SIMTIME)
ratio = (time.time() - begin) / (SIMTIME * DELAY / 1000.)
traci.close()
# there is no upper bound because the test machine may be slow
print("simulation respects the delay:", ratio > 0.8)
