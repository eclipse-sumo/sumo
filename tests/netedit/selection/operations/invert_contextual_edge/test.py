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
# @date    2016-11-25

# import common functions for netedit tests
import os
import sys

sys.path.append(os.path.join(os.environ.get("SUMO_HOME", "."), "tools"))
import neteditTestFunctions as netedit  # noqa

# Open netedit
neteditProcess, referencePosition = netedit.setupAndStart()

# go to inspect mode
netedit.changeMode("inspect")

# select edge using the contextual menu
netedit.contextualMenuOperation(referencePosition, netedit.positions.selection.laneCenter,
                                netedit.contextualMenu.edges.toggleEdgeSelected)

# invert selection, all lanes get selected instead of the edge
netedit.contextualMenuOperation(referencePosition, netedit.positions.selection.laneCenter,
                                netedit.contextualMenu.edges.invertSelection)

# invert again, the edge gets selected instead of the clicked lane, the other lane stays selected
netedit.contextualMenuOperation(referencePosition, netedit.positions.selection.laneCenter,
                                netedit.contextualMenu.edges.invertSelection)

# unselect the edge, only the other lane stays selected
netedit.contextualMenuOperation(referencePosition, netedit.positions.selection.laneCenter,
                                netedit.contextualMenu.edges.toggleEdgeSelected)

# go to select mode
netedit.changeMode("select")

# delete the selected elements to show the selection in the saved network
netedit.delete()

# check undo-redo
netedit.undo(referencePosition, 1)
netedit.redo(referencePosition, 1)

# save network and Netedit config
netedit.saveExistentFile("network")
netedit.saveExistentFile("neteditConfig")

# quit netedit
netedit.quit(neteditProcess)
