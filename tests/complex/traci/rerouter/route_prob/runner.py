#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
# @date    2026-12-15

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary('sumo'), "-c", "sumo.sumocfg"] + sys.argv[1:])

try:
    print("initial r1: '%s'" % traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r1"))
    print("initial r2: '%s'" % traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r2"))
    print("initial with key:", traci.rerouter.getParameterWithKey("rerouter_0", "routeProbReroute.r1"))
    print("initial missing: '%s'" % traci.rerouter.getParameter("rerouter_0", "routeProbReroute.missing"))

    traci.simulationStep()
    print("v0 route:", traci.vehicle.getRoute("v0"))

    for _ in range(4):
        traci.simulationStep()

    traci.rerouter.setParameter("rerouter_0", "routeProbReroute.r1", "0.0")
    print("after zeroing r1: '%s' '%s'" % (
        traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r1"),
        traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r2")))
    traci.rerouter.setParameter("rerouter_0", "routeProbReroute.r2", "1.0")
    print("after switch to r2: '%s' '%s'" % (
        traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r1"),
        traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r2")))
    traci.simulationStep()
    print("v1 route:", traci.vehicle.getRoute("v1"))

    for _ in range(4):
        traci.simulationStep()

    traci.rerouter.setParameter("rerouter_0", "routeProbReroute.r2", "0.0")
    traci.simulationStep()
    print("v2 route:", traci.vehicle.getRoute("v2"))

    for _ in range(4):
        traci.simulationStep()

    traci.route.add("r3", ["2fi", "2si", "2o"])
    traci.rerouter.setParameter("rerouter_0", "routeProbReroute.r3", "2.0")
    print("added r3: '%s'" % traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r3"))
    traci.simulationStep()
    print("v3 route:", traci.vehicle.getRoute("v3"))

    print("other before: '%s'" % traci.rerouter.getParameter("rerouter_other", "routeProbReroute.r1"))
    traci.rerouter.setParameter("rerouter_other", "routeProbReroute.r1", "1.0")
    print("other after: '%s'" % traci.rerouter.getParameter("rerouter_other", "routeProbReroute.r1"))

    for _ in range(4):
        traci.simulationStep()

    print("interval2 r1: '%s'" % traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r1"))
    print("interval2 r2: '%s'" % traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r2"))
    print("interval2 r3: '%s'" % traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r3"))

    for bad_val in ("-0.1", "abc", "", "nan", "inf"):
        try:
            traci.rerouter.setParameter("rerouter_0", "routeProbReroute.r1", bad_val)
        except traci.TraCIException:
            print("caught invalid value: '%s'" % bad_val)

    try:
        traci.rerouter.getParameter("rerouter_0", "routeProbReroute.")
    except traci.TraCIException:
        print("caught empty route on get")

    try:
        traci.rerouter.setParameter("rerouter_0", "routeProbReroute.", "1.0")
    except traci.TraCIException:
        print("caught empty route on set")

    try:
        traci.rerouter.setParameter("rerouter_0", "routeProbReroute.unknownRoute", "1.0")
    except traci.TraCIException:
        print("caught unknown route")

    try:
        traci.rerouter.getParameter("unknownRerouter", "routeProbReroute.r1")
    except traci.TraCIException:
        print("caught unknown rerouter on get")

    try:
        traci.rerouter.setParameter("unknownRerouter", "routeProbReroute.r1", "1.0")
    except traci.TraCIException:
        print("caught unknown rerouter on set")

    for _ in range(10):
        traci.simulationStep()

    print("after intervals r1: '%s'" % traci.rerouter.getParameter("rerouter_0", "routeProbReroute.r1"))
    try:
        traci.rerouter.setParameter("rerouter_0", "routeProbReroute.r1", "1.0")
    except traci.TraCIException:
        print("caught no active interval")
except traci.TraCIException as e:
    print("unexpected error:", e)
finally:
    traci.close()
