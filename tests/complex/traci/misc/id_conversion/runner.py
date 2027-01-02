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


from __future__ import print_function
from __future__ import absolute_import
import os
import sys
import warnings

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

if traci.isLibsumo() or traci.isLibtraci():
    # only the pure python client converts arguments
    sys.exit(0)


def check(label, func, *args, **kwargs):
    caught = []

    def showwarning(message, category, filename, *_):
        # the handler of a warning may call the client
        caught.append((category.__name__, os.path.basename(filename), traci.simulation.getTime(), message))

    with warnings.catch_warnings():
        warnings.simplefilter("always")
        warnings.showwarning = showwarning
        try:
            print(label, func(*args, **kwargs))
        except (traci.TraCIException, traci.FatalTraCIError) as e:
            print(label, type(e).__name__, e)
    for w in caught:
        print("    %s (%s, time %s): %s" % w)


traci.start([sumolib.checkBinary('sumo'), "-c", "sumo.sumocfg"] + sys.argv[1:])
veh = traci.vehicle
speed = [traci.constants.VAR_SPEED]
vehDomain = traci.constants.CMD_GET_VEHICLE_VARIABLE

check("add", veh.add, 0, "vertical")
traci.simulationStep()
check("getSpeed", veh.getSpeed, 0)
check("setSpeed int value", veh.setSpeed, 0, 5)
check("setSpeed str value", veh.setSpeed, "0", "3")
check("setParameter", veh.setParameter, 0, "foo", 42)
check("getParameter", veh.getParameter, 0, "foo")
check("getParameterWithKey", veh.getParameterWithKey, 0, "foo")
check("subscribe", veh.subscribe, 0, speed)
check("subscribeContext", veh.subscribeContext, 0, vehDomain, 100, speed)
check("simulationStep str value", traci.simulationStep, "2")
check("getSubscriptionResults", veh.getSubscriptionResults, 0)
check("getContextSubscriptionResults", veh.getContextSubscriptionResults, 0)
check("unsubscribe", veh.unsubscribe, 0)
check("unsubscribeContext", veh.unsubscribeContext, 0, vehDomain, 100)
traci.simulationStep()
check("after unsubscribe", veh.getSubscriptionResults, "0")
check("after unsubscribeContext", veh.getContextSubscriptionResults, "0")
check("subscribeParameterWithKey", veh.subscribeParameterWithKey, 0, "foo")
traci.simulationStep()
check("parameter subscription", veh.getSubscriptionResults, "0")
traci.close()
