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

# edit the custom junction shape of the loaded network without computing it before
netedit.changeMode("inspect")
netedit.contextualMenuOperation(referencePosition, netedit.positions.network.junction.cross.insideTopRight,
                                netedit.contextualMenu.junction.setCustomJunctionShape)

# disable grid to check snapping to edge corners alone
netedit.changeEditMode(netedit.attrs.modes.network.grid)

# drag the shape point at the top right corner 0.4m away from the top center corner
netedit.moveElementHorizontal(referencePosition, netedit.positions.network.junction.cross.cornerTopRight,
                              netedit.movements.snapToCorner)

# save network
netedit.saveExistentFile("neteditConfig")

# quit netedit
netedit.quit(neteditProcess)
