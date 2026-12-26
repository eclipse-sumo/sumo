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
# @date    2026-12-26

# import common functions for netedit tests
import os
import sys

sys.path.append(os.path.join(os.environ.get("SUMO_HOME", "."), "tools"))
import neteditTestFunctions as netedit  # noqa

# Open netedit
neteditProcess, referencePosition = netedit.setupAndStart()

# rebuild network
netedit.computeJunctions()

# go to move mode
netedit.changeMode("move")

# merge junctions automatically
netedit.changeEditMode(netedit.attrs.modes.network.mergingJunction)

# go to inspect mode
netedit.changeMode("inspect")

# inspect right junction
netedit.leftClick(referencePosition, netedit.positions.network.junction.cross.right)

# give the right junction a custom shape
netedit.modifyAttribute(netedit.attrs.junction.inspect.shape, "19,-6 31,-6 31,6 19,6")

# inspect central junction
netedit.leftClick(referencePosition, netedit.positions.network.junction.cross.center)

# give the central junction an elevation
netedit.modifyAttribute(netedit.attrs.junction.inspect.pos, "0,0,100")

# go to select mode
netedit.changeMode("select")

# select center, left and right junction
netedit.leftClick(referencePosition, netedit.positions.network.junction.cross.center)
netedit.leftClick(referencePosition, netedit.positions.network.junction.cross.left)
netedit.leftClick(referencePosition, netedit.positions.network.junction.cross.right)

# go to inspect mode
netedit.changeMode("inspect")

# inspect central junction of the selection
netedit.leftClick(referencePosition, netedit.positions.network.junction.cross.center)

# set invalid positions
netedit.modifyAttribute(netedit.attrs.junction.inspectSelection.pos, "dummyPosition")
netedit.modifyAttribute(netedit.attrs.junction.inspectSelection.pos, "")

# move the selection to elevation 0 (each junction lands where the next one was)
netedit.modifyAttribute(netedit.attrs.junction.inspectSelection.pos, "25,0")

# move the selection again
netedit.modifyAttribute(netedit.attrs.junction.inspectSelection.pos, "40,10")

# undo the second move and check redo of the first one
netedit.undo(referencePosition, 2)
netedit.redo(referencePosition, 1)

# rebuild network
netedit.computeJunctions()

# save Netedit config
netedit.saveExistentFile("neteditConfig")

# quit netedit
netedit.quit(neteditProcess)
