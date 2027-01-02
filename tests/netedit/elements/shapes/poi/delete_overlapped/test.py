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

# go to delete mode
netedit.changeMode("delete")

# left click over the first pair of overlapped POIs and select "Delete all"
netedit.leftClick(referencePosition, netedit.positions.elements.additionals.shapeA)
netedit.typeKey("down")
netedit.typeKey("down")
netedit.typeKey("down")
netedit.typeKey("down")
netedit.typeKey("space")

# the same for the second pair with a right click
netedit.rightClick(referencePosition, netedit.positions.elements.additionals.shapeD)
netedit.typeKey("down")
netedit.typeKey("down")
netedit.typeKey("down")
netedit.typeKey("down")
netedit.typeKey("space")

# one undo must restore both POIs of the second pair
netedit.undo(referencePosition, 1)

# save Netedit config
netedit.saveExistentFile("neteditConfig")

# quit netedit
netedit.quit(neteditProcess)
