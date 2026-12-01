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


from pathlib import Path
from subprocess import DEVNULL, run
import os
import sys
import xml.etree.ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa

fixture = Path(__file__).resolve().parent.parent / "output"
network = fixture / "input_net.net.xml"
routes = fixture / "one_vehicle" / "input_routes.rou.xml"
output = "event-statistics.xml"
command = [sumolib.checkBinary("sumo"), "-n", str(network), "-r", str(routes), "--end", "36",
           "--statistic-output", output, "--precision", "9", "--no-step-log", "--xml-validation", "never"]
for disable_duration_log in (False, True):
    flags = ["--duration-log.disable"] if disable_duration_log else []
    run(command + flags, check=True, stdout=DEVNULL)
    attributes = ET.parse(output).getroot().find("performance").attrib
    duration = float(attributes.get("eventHandlingDuration", "0"))
    print("duration log %s: event handling measured = %s" %
          ("disabled" if disable_duration_log else "enabled", duration > 0))
