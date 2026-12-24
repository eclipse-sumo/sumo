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
# @author  Pablo Alvarez Lopez

# import common functions for netedit tests
import os
import sys

sys.path.append(os.path.join(os.environ.get("SUMO_HOME", "."), "tools"))
import neteditTestFunctions as netedit  # noqa

# Open netedit
neteditProcess, referencePosition = netedit.setupAndStart()
netedit.loadFile(referencePosition, "demand", "input_routes_B", "rou.xml", 0)

# go to demand mode
netedit.changeSupermode("demand")

# go to vehicle mode
netedit.changeMode("vehicle")

# change vehicle
# netedit.changeElement("vehicleFrame", "trip")

# Select a class that can travel around this test network and revisit an edge.
netedit.modifyAttribute(netedit.attrs.trip.create.type, "loopType")

# create trip using two edges
netedit.leftClick(referencePosition, netedit.positions.elements.edge0)
netedit.leftClick(referencePosition, netedit.positions.elements.edge2)

# press enter to create route
netedit.typeKey("enter")

# go to inspect mode
netedit.changeMode("inspect")

# inspect vehicle
netedit.leftClick(referencePosition, netedit.positions.elements.demands.vehicleEdge)

# Replace the via list by clicking edges in order.
netedit.modifyBoolAttribute(netedit.attrs.trip.inspect.viaButton)
netedit.typeKey("backspace")
netedit.leftClick(referencePosition, netedit.positions.elements.edge4)
netedit.typeKey("backspace")
netedit.leftClick(referencePosition, netedit.positions.elements.edge1)
netedit.leftClick(referencePosition, netedit.positions.elements.edge3)
netedit.leftClick(referencePosition, netedit.positions.elements.edge1)
netedit.typeKey("enter")

# Cancel a second edit and keep the confirmed via list.
netedit.modifyBoolAttribute(netedit.attrs.trip.inspect.viaButton)
netedit.leftClick(referencePosition, netedit.positions.elements.edge4)
netedit.typeKey("esc")

# Undo and redo the single confirmed via edit.
netedit.undo(referencePosition, 1)
netedit.redo(referencePosition, 1)

netedit.saveExistentFile("demands")
netedit.quit(neteditProcess)
