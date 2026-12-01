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
# @date    2026-12-01

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
from sumolib import checkBinary  # noqa
import traci  # noqa


def matching_reservations(destination):
    return [(res.id, tuple(res.persons)) for res in traci.person.getTaxiReservations(0)
            if res.toEdge == destination]


traci.start([checkBinary("sumo"), "-n", "input_net4.net.xml", "-r", "input_routes.rou.xml",
             "--no-step-log", "--no-duration-log", "--persontrip.default.group", "shared",
             "--device.taxi.dispatch-algorithm", "traci"] + sys.argv[1:])

traci.simulationStep()
reservations = traci.person.getTaxiReservations(0)
print(len(reservations), "reservations")
shared, = [res for res in reservations if res.toEdge == "C2D2"]
print("Initial ride", shared.id, shared.persons)
print("Split ride", traci.person.splitTaxiReservation(shared.id, list(shared.persons[:2])))
traci.person.removeStages("other00")
traci.vehicle.dispatchTaxi("taxi_0", [shared.id])
traci.simulationStep(5)
print("Rides after split and dispatch", matching_reservations("C2D2"))
print("Ride after cancellation", matching_reservations("A0A1"))
traci.close()
