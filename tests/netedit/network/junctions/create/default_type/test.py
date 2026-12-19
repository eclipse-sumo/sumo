#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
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

sys.path.append(os.path.join(os.environ.get("SUMO_HOME", "."), "tools"))
import neteditTestFunctions as netedit  # noqa

neteditProcess, referencePosition = netedit.setupAndStart()
netedit.changeMode("createEdge")

# Create two junctions with the configured default.
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionA)
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionB)

# Start at an existing junction and create a third junction with the selected type.
netedit.modifyAttribute(netedit.attrs.edge.create.junctionType, "right_before_left")
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionB)
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionC)
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionC)
netedit.leftClick(referencePosition, netedit.positions.network.junction.positionA)

netedit.undo(referencePosition, 1)
netedit.redo(referencePosition, 1)
netedit.saveExistentFile("network")
netedit.quit(neteditProcess)
