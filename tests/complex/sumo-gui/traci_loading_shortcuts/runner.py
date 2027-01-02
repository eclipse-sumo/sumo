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

import os
import subprocess
import sys
import warnings

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", category=SyntaxWarning, message="invalid escape sequence")
    from pywinauto import Application

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


network = os.path.join(os.environ["SUMO_HOME"], "tests", "complex", "traci", "input_net.net.xml")
port = sumolib.miscutils.getFreeSocketPort()
command = [sumolib.checkBinary("sumo-gui"), "-n", network, "-S", "-Q", "--no-step-log",
           "--language", "en", "--remote-port", str(port)]
with subprocess.Popen(command) as process:
    try:
        connection = traci.connect(port, proc=process)
    except traci.FatalTraCIError:
        process.terminate()
        raise
    try:
        connection.simulationStep()
        app = Application().connect(process=process.pid)
        window = app.window(title_re=".* - SUMO .*")
        window.wait("ready")
        for key, title in [("^o", "Open Simulation Configuration"), ("^n", "Open Network"),
                           ("^+s", "Save SUMO Configuration")]:
            dialog = app.window(title=title)
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Key combinations may or may not work")
                for attempt in range(3):
                    window.send_keystrokes(key)
                    if dialog.exists(timeout=0.7):
                        break
            opened = dialog.exists(timeout=0)
            print(title + ":", opened)
            if opened:
                dialog.close()
                dialog.wait_not("visible")
        connection.simulationStep()
        print("Simulation time:", connection.simulation.getTime())
    finally:
        connection.close()
