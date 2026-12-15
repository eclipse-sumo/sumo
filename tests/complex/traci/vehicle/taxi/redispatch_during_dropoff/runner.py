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
# @date    2026-12-15


from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa


sumoBinary = sumolib.checkBinary('sumo')
traci.start([sumoBinary,
             "-n", "input_net4.net.xml",
             "-r", "input_routes.rou.xml",
             "--no-step-log",
             "--vehroute-output", "vehroutes.xml",
             "--tripinfo-output", "tripinfos.xml",
             "--stop-output", "stops.xml",
             "--device.taxi.dispatch-algorithm", "traci",
             ] + sys.argv[1:])

traci.simulationStep()
fleet = traci.vehicle.getTaxiFleet(0)
res_by_person = {r.persons[0]: r.id for r in traci.person.getTaxiReservations(0)}
traci.vehicle.dispatchTaxi(fleet[0], [res_by_person["a"]])

while traci.simulation.getMinExpectedNumber() > 0 and traci.simulation.getTime() < 500:
    traci.simulationStep()
    t = traci.simulation.getTime()
    if t == 81:
        active = {r.persons[0]: r.id for r in traci.person.getTaxiReservations(0)}
        order = ([active["a"]] if "a" in active else []) + [active["b"], active["b"], active["c"], active["c"]]
        traci.vehicle.dispatchTaxi(fleet[0], order)
        print("t=%.1f after_dispatch1 lane=%s" % (t, traci.vehicle.getLaneID(fleet[0])))
    elif t == 82:
        print("t=%.1f next_step1 lane=%s" % (t, traci.vehicle.getLaneID(fleet[0])))
    elif t == 100:
        active = {r.persons[0]: r.id for r in traci.person.getTaxiReservations(0)}
        order = ([active["a"]] if "a" in active else []) + [active["c"], active["c"], active["b"], active["b"]]
        traci.vehicle.dispatchTaxi(fleet[0], order)
        print("t=%.1f after_dispatch2 lane=%s" % (t, traci.vehicle.getLaneID(fleet[0])))
    elif t == 101:
        print("t=%.1f next_step2 lane=%s" % (t, traci.vehicle.getLaneID(fleet[0])))
traci.close()
