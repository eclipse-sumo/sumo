#!/usr/bin/env python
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

# Which side prints TraCI errors for each value of TRACI_PRINT_ERROR

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import traci.constants as tc  # noqa
import sumolib  # noqa


def run(value):
    if value is None:
        os.environ.pop("TRACI_PRINT_ERROR", None)
    else:
        os.environ["TRACI_PRINT_ERROR"] = value
    for stream in (sys.stdout, sys.stderr):
        print("TRACI_PRINT_ERROR=%s" % value, file=stream)
        stream.flush()
    traci.start([sumolib.checkBinary('sumo'), '-n', 'input_net.net.xml', '--no-step-log'] + sys.argv[1:])
    # error answer
    try:
        traci.vehicle.getSpeed("unknown")
    except traci.TraCIException as e:
        print(e)
    # "not implemented" answer
    try:
        traci.gui.getIDList()
    except traci.TraCIException as e:
        print(e)
    # error within a subscription result, a POI has no speed
    traci.junction.subscribeContext(traci.junction.getIDList()[0], tc.CMD_GET_POI_VARIABLE, 1e6, [tc.VAR_SPEED])
    traci.poi.add("poi", 0, 0, (255, 0, 0))
    try:
        traci.simulationStep()
    except traci.TraCIException as e:
        print(e)
    sys.stdout.flush()
    sys.stderr.flush()
    traci.close()


for value in (None, "server", "client", "libsumo", "none", "all"):
    run(value)
