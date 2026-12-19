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

from contextlib import contextmanager
import os
import subprocess
import sys
import warnings
import winreg

from pywinauto import Application

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


@contextmanager
def gui():
    port = sumolib.miscutils.getFreeSocketPort()
    net = os.path.join(os.environ["SUMO_HOME"], "tests", "complex", "traci", "input_net.net.xml")
    command = [sumolib.checkBinary("sumo-gui"), "-n", net, "-S", "-Q", "--language", "en",
               "--no-step-log", "--remote-port", str(port)]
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
            yield connection, app, window
        finally:
            connection.close()


def transfer(source, destination, x, y, zoom, angle):
    first, _, _ = source
    second, _, _ = destination
    view = first.gui.DEFAULT_VIEW
    first.gui.setOffset(view, x, y)
    first.gui.setZoom(view, zoom)
    first.gui.setAngle(view, angle)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Key combinations may or may not work")
        for (connection, app, window), shortcut in [(source, "^%c"), (destination, "^%v")]:
            window.send_keystrokes("^i")
            dialog = app.window(title="Edit Viewport")
            dialog.wait("ready")
            dialog.send_keystrokes(shortcut)
            dialog.send_keystrokes("%o")
            dialog.wait_not("visible")
            connection.simulationStep()
    offset = second.gui.getOffset(view)
    print("Viewport: %.1f %.1f %.1f %.1f" % (offset[0], offset[1], second.gui.getZoom(view), second.gui.getAngle(view)))


registry_path = r"Software\sumo-gui\Shared Viewport\viewport"
try:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path) as key:
        previous = winreg.QueryValueEx(key, "xml")
except FileNotFoundError:
    previous = None
try:
    with gui() as one, gui() as two:
        transfer(one, two, 25, 38, 170, 20)
        transfer(two, one, 74, 90, 220, 45)
finally:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path, access=winreg.KEY_SET_VALUE) as key:
            if previous is None:
                winreg.DeleteValue(key, "xml")
            else:
                winreg.SetValueEx(key, "xml", 0, previous[1], previous[0])
    except FileNotFoundError:
        pass
