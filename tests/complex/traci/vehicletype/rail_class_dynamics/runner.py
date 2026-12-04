#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2001-2026 German Aerospace Center (DLR) and others.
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
# @author  OpenAI Codex
# @date    2026-12-04

import os
import sys

sys.path.insert(0, os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml",
             "--additional-files", "input_additional.add.xml", "--no-step-log", "--duration-log.disable"] + sys.argv[1:])
try:
    print("type accel decel emergencyDecel")
    for type_id in ("subway", "cable", "passenger", "urbanRail", "highDecel", "explicit"):
        accel = traci.vehicletype.getAccel(type_id)
        decel = traci.vehicletype.getDecel(type_id)
        emergency = traci.vehicletype.getEmergencyDecel(type_id)
        print(f"{type_id} {accel:.2f} {decel:.2f} {emergency:.2f}")
finally:
    traci.close()
