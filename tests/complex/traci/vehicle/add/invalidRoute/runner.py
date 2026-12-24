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
# @date    2026-12-24

"""Adding a vehicle with an invalid route must fail instantly."""

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa


def add(vehID, routeID, depart="now"):
    try:
        traci.vehicle.add(vehID, routeID, depart=depart)
        print("  added", vehID)
    except traci.TraCIException as e:
        print("  not added:", e)


def step():
    traci.simulationStep()
    for vehID in traci.simulation.getDepartedIDList():
        print("  departed", vehID, traci.vehicle.getRoute(vehID))


args = ["-n", "input_net2.net.xml", "-a", "input_additional.add.xml", "--no-step-log"] + sys.argv[1:]
traci.start([sumolib.checkBinary("sumo")] + args)
try:
    for options in (["--ignore-route-errors.discard"], ["--max-depart-delay.invalid", "20"]):
        print(" ".join(options))
        traci.load(args + options)
        traci.route.add("valid", ["SC", "CN"])
        traci.route.add("trip", ["EC", "NC"])
        traci.route.add("closed", ["WC", "CE"])
        traci.route.add("closedLater", ["EC", "CW", "WC", "CE"])
        traci.route.add("disconnected", ["SC", "WC", "CE"])
        add("closedLater", "closedLater", "5")
        add("valid", "valid")
        add("changedRoute", "valid")
        # edge WC is closed in the first step and vehicle 'changedRoute' has to wait for space
        step()
        try:
            traci.vehicle.setRoute("changedRoute", ["SC", "WC", "CE"])
            print("  route changed")
        except traci.TraCIException as e:
            print("  route not changed:", e)
        add("trip", "trip")
        add("closed", "closed")
        add("disconnected", "disconnected")
        while traci.simulation.getTime() < 10:
            step()
finally:
    traci.close()
