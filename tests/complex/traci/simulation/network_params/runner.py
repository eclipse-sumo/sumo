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
# @date    2026-12-14

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa

netFile = "input_net.net.xml"
if not os.path.exists(netFile):
    netFile = os.path.join(os.path.dirname(os.path.abspath(__file__)), netFile)

net = sumolib.net.readNet(netFile)
if hasattr(net, "getParams"):
    print("sumolib.params", sorted(net.getParams().items()))
    print("sumolib.bbox", net.getParam("bbox"))
    print("sumolib.edgeOnly", net.getParam("edgeOnly"))
    print("sumolib.nodeOnly", net.getParam("nodeOnly"))
    print("sumolib.tlsOnly", net.getParam("tlsOnly"))
else:
    print("sumolib.params unsupported")

traci.start([sumolib.checkBinary("sumo"), "-n", netFile, "--no-step-log"] + sys.argv[1:])
traci.simulationStep()
for key in ("bbox", "keep", "drop", "edgeOnly", "laneOnly", "nodeOnly", "tlsOnly"):
    print("traci.%s" % key, repr(traci.simulation.getParameter("", key)))
traci.close()
