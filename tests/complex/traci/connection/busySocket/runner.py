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

# @file    runner.py
# @author  Daniel Krajzewicz
# @author  Michael Behrisch
# @date    2011-03-02

from __future__ import absolute_import
from __future__ import print_function

import os
import subprocess
import sys
import shutil
import socket

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

sumoOptions = [a for a in sys.argv[1:] if a.startswith('--')]
positionalArgs = [a for a in sys.argv[1:] if not a.startswith('--')]
sumoBinary = sumolib.checkBinary(positionalArgs[0])
if positionalArgs[0] == "sumo":
    addOption = ["-c", "sumo.sumocfg"]
else:
    addOption = ["-S", "-Q", "-c", "sumo_log.sumocfg"]
PORT = sumolib.miscutils.getFreeSocketPort()
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.bind(('', PORT))

sumoProc = subprocess.Popen([sumoBinary, "--remote-port", str(PORT)] + addOption + sumoOptions,
                            stdout=sys.stdout)
error = None
try:
    traci.init(PORT, numRetries=5)
    traci.close()
except traci.FatalTraCIError as e:
    error = str(e)
sumoProc.wait()
if error is not None:
    print(error, file=sys.stderr)
sys.stdout.flush()
if os.path.exists("lastrun.stderr"):
    f = open("lastrun.stderr")
    shutil.copyfileobj(f, sys.stderr)
    f.close()
s.close()
