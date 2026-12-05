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


def expect_rejection(operation, *args, **kwargs):
    polygons = traci.polygon.getIDList()
    try:
        operation(*args, **kwargs)
    except traci.TraCIException:
        assert traci.polygon.getIDList() == polygons
    else:
        raise AssertionError("Invalid animation parameters were accepted")


traci.start([sumolib.checkBinary("sumo"), "-c", "sumo.sumocfg"])
traci.simulationStep()
traci.poi.add("point", 10, 10, (255, 0, 0, 255))
traci.polygon.add("area", [(0, 0), (10, 0), (0, 10)], (255, 255, 255, 255))
for alpha in (-1, 256):
    expect_rejection(traci.polygon.addDynamics, "area", timeSpan=[0, 1], alphaSpan=[0, alpha])
expect_rejection(traci.polygon.addDynamics, "area", timeSpan=[0, float("inf")], alphaSpan=[0, 255])
traci.polygon.addDynamics("area", timeSpan=[0, 2], alphaSpan=[0, 255])
for domain, objectID in ((traci.poi, "point"), (traci.vehicle, "horiz")):
    expect_rejection(domain.highlight, objectID, alphaMax=100, duration=0)
    expect_rejection(domain.highlight, objectID, alphaMax=0, duration=3)
    expect_rejection(domain.highlight, objectID, alphaMax=255, duration=float("inf"))
    domain.highlight(objectID)
    domain.highlight(objectID, alphaMax=255, duration=2, type=255)
    assert objectID + "_hl0" in traci.polygon.getIDList()
    assert objectID + "_hl1" in traci.polygon.getIDList()
traci.simulationStep()
traci.close()
print("Rejected invalid animation parameters and created permanent and timed highlights.")
