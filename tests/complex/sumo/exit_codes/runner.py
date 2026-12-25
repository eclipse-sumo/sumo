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
# @date    2026-12-25

"""Checks the exit codes of the applications (#12840)"""

import os
import socket
import subprocess
import sys

sys.path.append(os.path.join(os.environ['SUMO_HOME'], "tools"))
import sumolib  # noqa

APPLICATIONS = ["sumo", "netconvert", "netgenerate", "duarouter", "jtrrouter", "marouter", "dfrouter",
                "od2trips", "polyconvert", "activitygen"]


def check(name, args, **kwargs):
    code = subprocess.call(args, **kwargs)
    sys.stderr.flush()
    print(name, "exit code:", code)
    sys.stdout.flush()


for app in APPLICATIONS:
    check(app + " unknown option", [sumolib.checkBinary(app), "--unknown-option"])

sumo = sumolib.checkBinary("sumo")
check("sumo broken network", [sumo, "-n", "input_net.net.xml"])
check("sumo broken configuration", [sumo, "-c", "sumo.sumocfg"])

server = socket.socket()
if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
    # windows would otherwise allow sumo to bind the port a second time
    server.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
server.bind(("", 0))
server.listen(1)
# the messages depend on the port number and the platform
check("sumo occupied port", [sumo, "--remote-port", str(server.getsockname()[1])],
      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
server.close()
