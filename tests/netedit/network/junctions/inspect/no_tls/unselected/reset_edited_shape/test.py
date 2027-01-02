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

import os
import sys

sys.path.append(os.path.join(os.environ.get("SUMO_HOME", "."), "tools"))
import neteditTestFunctions as netedit  # noqa

neteditProcess, referencePosition = netedit.setupAndStart()
netedit.computeJunctions()
netedit.changeMode("inspect")

# Give the central junction a custom polygon before opening its shape editor.
netedit.leftClick(referencePosition, netedit.positions.network.junction.cross.center)
netedit.modifyAttribute(netedit.attrs.junction.inspect.shape, "-10,-5 -5,-10 5,-10 10,-5 5,10 -5,10")
netedit.computeJunctions()
netedit.contextualMenuOperation(referencePosition, netedit.positions.network.junction.cross.center,
                                netedit.contextualMenu.junction.setCustomJunctionShape)
netedit.contextualMenuOperation(referencePosition, netedit.positions.network.junction.cross.center,
                                netedit.contextualMenu.editedShape.reset)
netedit.typeKey("enter")
netedit.undo(referencePosition, 1)
netedit.redo(referencePosition, 1)
netedit.saveExistentFile("network")
netedit.quit(neteditProcess)
