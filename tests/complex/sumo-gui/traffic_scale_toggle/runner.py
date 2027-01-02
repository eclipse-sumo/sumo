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
import subprocess
import sys
import warnings

from pywinauto import Application

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


net = os.path.join(os.environ["SUMO_HOME"], "tests", "complex", "traci", "input_net.net.xml")
port = sumolib.miscutils.getFreeSocketPort()
command = [sumolib.checkBinary("sumo-gui"), "-n", net, "-S", "-Q", "--language", "en", "--scale", "0.5",
           "--no-step-log", "--remote-port", str(port)]
with subprocess.Popen(command) as process:
    try:
        connection = traci.connect(port, proc=process)
    except traci.FatalTraCIError:
        process.terminate()
        raise
    try:
        connection.simulationStep()
        window = Application().connect(process=process.pid).window(title_re=".* - SUMO .*")
        window.wait("ready")
        print("Configured scale:", connection.simulation.getScale())
        for _ in range(2):
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Key combinations may or may not work")
                window.send_keystrokes("%c")
            connection.simulationStep()
            print("After toggling:", connection.simulation.getScale())
    finally:
        connection.close()
