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
# @date    2026-12-25

# import common functions for netedit tests
import os
import sys

sys.path.append(os.path.join(os.environ.get("SUMO_HOME", "."), "tools"))
import neteditTestFunctions as netedit  # noqa

# Open netedit
neteditProcess, referencePosition = netedit.setupAndStart()

# go to inspect mode
netedit.changeMode("inspect")

# inspect rerouter, interval and destProbReroute
netedit.leftClickOffset(referencePosition, netedit.positions.elements.edge5, -20, -277)
netedit.leftClickOffset(referencePosition, netedit.positions.elements.edge5, 30, -277)
netedit.leftClickOffset(referencePosition, netedit.positions.elements.edge5, 97, -277)

# change the destination from terminateRoute to an edge
netedit.modifyAttribute(2, "Edge2")

# delete the new destination edge
netedit.changeMode("delete")
netedit.protectElements()
netedit.leftClick(referencePosition, netedit.positions.elements.edge2)

# Check undo and redo
netedit.undo(referencePosition, 2)
netedit.redo(referencePosition, 2)

# save netedit config
netedit.saveExistentFile("neteditConfig")

# quit netedit
netedit.quit(neteditProcess)
