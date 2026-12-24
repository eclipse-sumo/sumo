#!/usr/bin/env python
# -*- coding: utf-8 -*-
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
# @author  Josh
# @date    2026-12-14

from __future__ import print_function

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def safe_get(veh_id, key):
    try:
        print("get %s=%s" % (key, traci.vehicle.getParameter(veh_id, key)))
    except traci.TraCIException:
        print("get %s=ERROR" % key)


def safe_set(veh_id, key, val):
    try:
        traci.vehicle.setParameter(veh_id, key, val)
        print("set %s=%s ok" % (key, val))
    except traci.TraCIException:
        print("set %s=%s ERROR" % (key, val))


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml",
             "-r", "input_routes.rou.xml", "--no-step-log"] + sys.argv[1:])
try:
    traci.simulationStep()
    safe_get("ev", "device.battery.capacity")
    safe_set("ev", "device.battery.capacity", "-100")
    safe_get("ev", "device.battery.capacity")
    safe_set("ev", "device.battery.capacity", "40000")
    safe_get("ev", "device.battery.capacity")
    safe_set("ev", "device.battery.chargeLevel", "20000")
    safe_get("ev", "device.battery.chargeLevel")
    safe_get("ev", "device.battery.maximumChargeRate")
    safe_set("ev", "device.battery.maximumChargeRate", "80000")
    safe_get("ev", "device.battery.maximumChargeRate")
    safe_set("ev", "device.battery.maximumChargeRate", "-1")
    safe_get("ev", "device.battery.maximumChargeRate")
    safe_get("ev", "device.battery.stoppingThreshold")
    safe_set("ev", "device.battery.stoppingThreshold", "1.5")
    safe_get("ev", "device.battery.stoppingThreshold")
    safe_set("ev", "device.battery.stoppingThreshold", "-1")
    safe_get("ev", "device.battery.stoppingThreshold")
    safe_get("ev", "device.battery.stoppingTreshold")
    safe_set("ev", "device.battery.stoppingTreshold", "0.75")
    safe_get("ev", "device.battery.stoppingThreshold")
finally:
    traci.close()
