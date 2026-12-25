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
# @date    2026-12-25

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary('sumo'),
             "-n", "input_net.net.xml",
             "-r", "input_routes.rou.xml",
             "--lanechange-output", "lanechanges.xml",
             "--lateral-resolution", "0.8",
             "--no-step-log",
             ] + sys.argv[1:])

vehID = "v0"
requested = False
for i in range(7):
    traci.simulationStep()
    laneID = traci.vehicle.getLaneID(vehID)
    print("t=%s lane=%s latPos=%.2f" % (traci.simulation.getTime(), laneID,
                                        traci.vehicle.getLateralLanePosition(vehID)))
    if laneID.startswith(":") and not requested:
        # request a change to the opposite direction while on the zipper junction
        traci.vehicle.changeLaneRelative(vehID, 1, 10)
        requested = True

traci.close()
