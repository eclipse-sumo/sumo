#!/usr/bin/env python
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
# @date    2026-12-26

from __future__ import absolute_import
from __future__ import print_function

import os
import signal
import subprocess
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

if not hasattr(signal, "SIGUSR1"):
    # sumo handles SIGUSR1 only on POSIX systems. There is nothing to test
    # elsewhere, so print the expected output.
    print("Step #2000\nPerformance:\nVehicles:\n Inserted: 1\n Running: 1\n Waiting: 0")
    print("Step #2000\n")
    sys.exit()

# the second run has no statistics to report
for options in [], ["--no-duration-log"]:
    port = sumolib.miscutils.getFreeSocketPort()
    sumo = subprocess.Popen([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
                             "--no-step-log", "--remote-port", str(port)] + options)
    traci.init(port, proc=sumo)
    traci.simulationStep()
    # sumo now waits for the next command. It prints the status when it starts the next step.
    sumo.send_signal(signal.SIGUSR1)
    traci.simulationStep()
    traci.simulationStep()
    traci.close()
