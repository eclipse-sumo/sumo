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
# @date    2026-12-03

import argparse
import os
from pathlib import Path
import sys

if os.environ.get("SUMO_HOME"):
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


def try_replacement(method, replace):
    route = traci.vehicle.getRoute(train)
    route_ids = set(traci.route.getIDList())
    try:
        replace()
        print("%s accepted %s" % (method, traci.vehicle.getRoute(train)))
    except traci.TraCIException:
        print("%s rejected" % method)
        print("Route unchanged:", traci.vehicle.getRoute(train) == route)
        print("Route IDs unchanged:", set(traci.route.getIDList()) == route_ids)


tests_root = Path(__file__).resolve().parents[4]
if not (tests_root / "sumo").is_dir() and os.environ.get("TEXTTEST_HOME"):
    tests_root = Path(os.environ["TEXTTEST_HOME"])
case = tests_root / "sumo" / "rail" / "bugs" / "ticket12873"
parser = argparse.ArgumentParser()
parser.add_argument("--case", choices=("occupied", "downstream"), required=True)
options, sumo_args = parser.parse_known_args()
traci.start([sumolib.checkBinary("sumo"), "-n", str(case / "net.net.xml"),
             "-r", str(case / "input_routes.rou.xml"), "--no-step-log"] + sumo_args)
train = "v_1"
unsafe = ("-E4", "-E3", "-E3.50", "-E0")

try:
    traci.simulationStep(3)
    print("Current edge:", traci.vehicle.getRoadID(train))
    if options.case == "occupied":
        traci.route.add("unsafe", unsafe)
        try_replacement("setRoute", lambda: traci.vehicle.setRoute(train, unsafe))
        try_replacement("setRouteID", lambda: traci.vehicle.setRouteID(train, "unsafe"))
    else:
        traci.route.add("downstream", ("-E4", "-E8", "-E7", "-E6"))
        traci.vehicle.setRouteID(train, "downstream")
        print("Downstream route accepted:", traci.vehicle.getRoute(train))
        try_replacement("same step", lambda: traci.vehicle.setRoute(train, unsafe))
        traci.simulationStep()
        try_replacement("next step", lambda: traci.vehicle.setRoute(train, unsafe))

    arrived = []
    collided = set()
    while traci.simulation.getMinExpectedNumber() and traci.simulation.getTime() < 100:
        traci.simulationStep()
        arrived.extend(traci.simulation.getArrivedIDList())
        collided.update(traci.simulation.getCollidingVehiclesIDList())
    print("Arrived trains:", sorted(arrived))
    print("Colliding trains:", sorted(collided))
finally:
    traci.close()
