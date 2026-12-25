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
# @author  blessedefe4real
# @date    2026-12-02

# removing a POI or polygon with an active subscription must not cause an error


from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

traci.start([sumolib.checkBinary('sumo'), "-n", "input_net.net.xml", "--no-step-log"] + sys.argv[1:])
traci.poi.add("poi", 1, 1, (1, 2, 3, 4), "test")
traci.polygon.add("poly", ((1, 1), (1, 10), (10, 10)), (1, 2, 3, 4), False, "test")
traci.poi.subscribe("poi", (traci.constants.VAR_POSITION,))
traci.polygon.subscribe("poly", (traci.constants.VAR_TYPE,))
traci.simulationStep()
print("poi", traci.poi.getSubscriptionResults("poi"))
print("poly", traci.polygon.getSubscriptionResults("poly"))
traci.poi.remove("poi")
traci.polygon.remove("poly")
traci.simulationStep()
print("all poi results", traci.poi.getAllSubscriptionResults())
print("all poly results", traci.polygon.getAllSubscriptionResults())
traci.simulationStep()
print("poi count", traci.poi.getIDCount())
print("poly count", traci.polygon.getIDCount())
traci.close()
