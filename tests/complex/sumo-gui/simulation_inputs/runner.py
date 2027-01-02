#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License, v. 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-18

from pathlib import Path
import subprocess
import sys
import time
import warnings
from xml.etree import ElementTree

from PIL import ImageChops

warnings.filterwarnings("ignore", category=ResourceWarning)  # PyAutoGUI dependencies leave files open.
import pyautogui  # noqa: E402

sys.path.append(str(Path(__file__).resolve().parents[4] / "tools"))
import sumolib  # noqa: E402


network = Path(__file__).parent.parent / "pyautogui_start_stop" / "input_net.net.xml"
command = [sumolib.checkBinary("sumo-gui"), "-n", str(network), "--window-size", "800,600",
           "--window-pos", "50,50", "--end", "100", "-Q", "--vehroute-output", "routes.xml"]

with subprocess.Popen(command) as simulation:
    try:
        time.sleep(2)
        region = (350, 250, 200, 130)
        before = pyautogui.screenshot(region=region).convert("RGB")
        pyautogui.hotkey("ctrl", "shift", "i")
        time.sleep(0.5)
        after = pyautogui.screenshot(region=region).convert("RGB")
        if ImageChops.difference(before, after).getbbox():
            pyautogui.write("input_routes.rou.xml")
            pyautogui.press("tab", presses=2)
            pyautogui.write("input_additional.add.xml")
            pyautogui.hotkey("alt", "l")
            time.sleep(1)
        pyautogui.hotkey("ctrl", "a")
        if simulation.wait(timeout=20) != 0:
            raise RuntimeError("SUMO-GUI exited with an error")
    finally:
        if simulation.poll() is None:
            simulation.terminate()

route = ElementTree.parse("routes.xml").find("vehicle[@id='interactive']/route")
print("Route:", route.get("edges") if route is not None else "-")
detector = Path("interactive-detector.xml")
intervals = ElementTree.parse(detector).findall("interval[@id='interactiveDetector']") if detector.exists() else []
print("Vehicles detected:", sum(int(interval.get("nVehContrib")) for interval in intervals))
