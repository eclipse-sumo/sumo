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
             "-a", "input_additional.add.xml",
             "-r", "input_routes.rou.xml",
             "--no-step-log",
             "--vehroute-output", "vehroutes.xml",
             "--tripinfo-output", "tripinfos.xml",
             "--stop-output", "stops.xml",
             "--device.taxi.dispatch-algorithm", "traci",
             ] + sys.argv[1:])

traci.simulationStep()
fleet = traci.vehicle.getTaxiFleet(0)
res = {r.persons[0]: r.id for r in traci.person.getTaxiReservations(0)}
traci.vehicle.dispatchTaxi(fleet[0], [res["a"], res["b"], res["a"], res["b"]])

while traci.simulation.getMinExpectedNumber() > 0 and traci.simulation.getTime() < 500:
    traci.simulationStep()
    t = traci.simulation.getTime()
    if t == 91:
        active = {r.persons[0]: r.id for r in traci.person.getTaxiReservations(0)}
        order = []
        for pid in ("a", "b"):
            if pid in active:
                order.append(active[pid])
        order += [active["c"], active["c"], active["d"], active["d"]]
        traci.vehicle.dispatchTaxi(fleet[0], order)
        print("t=%.1f after_dispatch lane=%s" % (t, traci.vehicle.getLaneID(fleet[0])))
    elif t == 92:
        print("t=%.1f next_step lane=%s" % (t, traci.vehicle.getLaneID(fleet[0])))
traci.close()
