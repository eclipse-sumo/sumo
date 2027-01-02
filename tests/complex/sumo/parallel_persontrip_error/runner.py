#!/usr/bin/env python3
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
# @author  Josh
# @date    2026-12-07

import os
import subprocess
import sys

sumo_home = os.environ["SUMO_HOME"]
sumo_binary = os.environ.get("SUMO_BINARY", os.path.join(sumo_home, "bin", "sumo"))
net_file = os.path.join(sumo_home, "tests", "sumo", "three_split.net.xml")
cmd = [
    sumo_binary,
    "-n", net_file,
    "-r", "input_routes.rou.xml",
    "--threads", "2",
    "--no-step-log",
]
try:
    proc = subprocess.run(cmd, timeout=5)
    print("returncode:", proc.returncode)
except subprocess.TimeoutExpired:
    print("DEADLOCK: sumo timed out", file=sys.stderr)
    sys.exit(1)
