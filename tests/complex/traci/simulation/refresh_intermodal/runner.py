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

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def service(depart=0, mode=traci.constants.ROUTING_MODE_DEFAULT):
    stages = traci.simulation.findIntermodalRoute("SC", "CN", modes="public", depart=depart, routingMode=mode,
                                                  departPos=10, arrivalPos=70)
    return [(stage.line, round(stage.travelTime, 2)) for stage in stages if stage.type == traci.constants.STAGE_DRIVING]


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "-a", "input_additional.add.xml",
             "--no-step-log"] + sys.argv[1:])
try:
    print("initial", service())
    print("initial aggregated", service(mode=traci.constants.ROUTING_MODE_AGGREGATED))
    print("route stop offsets", service(depart=195))
    traci.route.add("route", ["SC", "CN"])
    traci.vehicle.add("bus", "route")
    traci.vehicle.setLine("bus", "express")
    traci.vehicle.setBusStop("bus", "start", until=10)
    traci.vehicle.setBusStop("bus", "end", until=30)
    print("cached", service())
    traci.simulation.resetIntermodalRouter()
    print("added", service())
    print("added aggregated", service(mode=traci.constants.ROUTING_MODE_AGGREGATED))
    traci.simulationStep()
    traci.vehicle.setStopParameter("bus", 1, "until", "45")
    traci.simulation.resetIntermodalRouter()
    print("retimed", service())
    traci.vehicle.setLine("bus", "")
    traci.simulation.resetIntermodalRouter()
    print("removed", service())
    print("other service", service(depart=195))
finally:
    traci.close()
