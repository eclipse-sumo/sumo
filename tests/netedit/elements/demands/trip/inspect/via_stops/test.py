#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2009-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    test.py
# @author  Mark Colley
# @date    2019-07-16

# import common functions for netedit tests
import os
import sys

sys.path.append(os.path.join(os.environ.get("SUMO_HOME", "."), "tools"))
import neteditTestFunctions as netedit  # noqa

# Open netedit
neteditProcess, referencePosition = netedit.setupAndStart()

# go to demand mode
netedit.changeSupermode("demand")

# go to vehicle mode
netedit.changeMode("vehicle")

# change vehicle
# netedit.changeElement("vehicleFrame", "trip")

# create trip using two edges
netedit.leftClick(referencePosition, netedit.positions.elements.edge0)
netedit.leftClick(referencePosition, netedit.positions.elements.edge2)

# press enter to create route
netedit.typeKey("enter")

# go to inspect mode
netedit.changeMode("inspect")

# inspect vehicle
netedit.leftClick(referencePosition, netedit.positions.elements.demands.vehicleEdge)

# set via before the trip has stops (no warning)
netedit.modifyAttribute(netedit.attrs.trip.inspect.via, "Edge1")

# add a stop on an edge that via does not contain (warning)
netedit.changeMode("stop")
netedit.changeElement("stopFrame", "stopLane")
netedit.leftClick(referencePosition, netedit.positions.elements.edge2)

# inspect trip
netedit.changeMode("inspect")
netedit.leftClick(referencePosition, netedit.positions.elements.demands.vehicleEdge)

# via contains the edge of the stop (no warning)
netedit.modifyAttribute(netedit.attrs.trip.inspect.via, "Edge1 Edge2")

# via doesn't contain the edge of the stop (warning)
netedit.modifyAttribute(netedit.attrs.trip.inspect.via, "Edge1")

# empty via (no warning)
netedit.modifyAttribute(netedit.attrs.trip.inspect.via, "")

# Check undo redo
netedit.checkUndoRedo(referencePosition)

# save Netedit config
netedit.saveExistentFile("neteditConfig")

# quit netedit
netedit.quit(neteditProcess)
