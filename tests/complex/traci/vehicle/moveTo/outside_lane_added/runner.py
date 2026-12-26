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
# @author  Mark Colley
# @date    2026-12-26


from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary("sumo"),
             '-n', 'input_net.net.xml',
             '-r', 'input_routes.rou.xml',
             '--no-step-log', '-S', '-Q'] + sys.argv[1:])
traci.simulationStep()

# lane B_0 forbids passenger cars and has no connection from edge A
for vehID in ("truck", "car"):
    for laneID, pos in (("C_0", -50), ("C_0", -120), ("B_0", -3), ("C_0", -300)):
        print("%s moveTo %s %s" % (vehID, laneID, pos))
        try:
            traci.vehicle.moveTo(vehID, laneID, pos)
        except traci.TraCIException as e:
            print("  %s" % e)
        print("  lane=%s pos=%.2f" % (traci.vehicle.getLaneID(vehID), traci.vehicle.getLanePosition(vehID)))
traci.close()
