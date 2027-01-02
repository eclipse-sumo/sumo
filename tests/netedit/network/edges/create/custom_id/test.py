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
# @date    2026-12-01

# import common functions for netedit tests
import os
import sys

sys.path.append(os.path.join(os.environ.get("SUMO_HOME", "."), "tools"))
import neteditTestFunctions as netedit  # noqa

# Open netedit
neteditProcess, referencePosition = netedit.setupAndStart()

# rebuild network
netedit.computeJunctions()

# Change to create mode
netedit.changeMode("createEdge")

# Reject a malformed ID before either junction is created.
netedit.modifyAttribute(netedit.attrs.edge.create.id, "bad id")
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionA)
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionB)

# Create a named edge and verify an existing ID is rejected elsewhere.
netedit.modifyAttribute(netedit.attrs.edge.create.id, "north")
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionA)
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionB)
netedit.modifyAttribute(netedit.attrs.edge.create.id, "north")
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionE)
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionF)

# Use the generated ID when the field is blank.
netedit.modifyAttribute(netedit.attrs.edge.create.id, "")
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionC)
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionD)

# Honor an explicit ID even when a reverse edge already exists.
netedit.modifyAttribute(netedit.attrs.edge.create.id, "south")
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionB)
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionA)

# Undo and redo a named pair as one creation action.
netedit.changeEditMode(netedit.attrs.modes.network.twoWayMode)
netedit.modifyAttribute(netedit.attrs.edge.create.id, "-:paired")
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionE)
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionF)
netedit.undo(referencePosition, 1)
netedit.saveExistentFile("network")
netedit.redo(referencePosition, 1)
netedit.saveFileAs(referencePosition, "network", "net.xml", 0)

netedit.quit(neteditProcess)
