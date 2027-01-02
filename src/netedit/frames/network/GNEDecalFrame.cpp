/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2001-2026 German Aerospace Center (DLR) and others.
// This program and the accompanying materials are made available under the
// terms of the Eclipse Public License 2.0 which is available at
// https://www.eclipse.org/legal/epl-2.0/
// This Source Code may also be made available under the following Secondary
// Licenses when the conditions for such availability set forth in the Eclipse
// Public License 2.0 are satisfied: GNU General Public License, version 2
// or later which is available at
// https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
// SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later
/****************************************************************************/
/// @file    GNEDecalFrame.cpp
/// @author  Pablo Alvarez Lopez
/// @date    Jul 2023
///
// The Widget for add polygons
/****************************************************************************/


#include <netedit/GNEViewNet.h>
#include <utils/common/Translation.h>
#include <utils/gui/div/GUIDesigns.h>

#include "GNEDecalFrame.h"

FXDEFMAP(GNEDecalFrame) GNEDecalFrameMap[] = {
    FXMAPFUNC(SEL_COMMAND, GNEDecalFrame::ID_EDIT_DECALS, GNEDecalFrame::onCmdEditDecals)
};

FXIMPLEMENT(GNEDecalFrame, GNEFrame, GNEDecalFrameMap, ARRAYNUMBER(GNEDecalFrameMap))

// ===========================================================================
// method definitions
// ===========================================================================

GNEDecalFrame::GNEDecalFrame(GNEViewParent* viewParent, GNEViewNet* viewNet) :
    GNEFrame(viewParent, viewNet, TL("Decals")) {
    GUIDesigns::buildFXButton(getContentFrame(), TL("Edit decals"), "", "", nullptr,
                             this, ID_EDIT_DECALS, GUIDesignButton);
    new FXLabel(getContentFrame(), TL("Select a decal in the editor.\nShift-click the map to place it."),
                nullptr, JUSTIFY_LEFT | LAYOUT_FILL_X);
}


GNEDecalFrame::~GNEDecalFrame() {

}


long
GNEDecalFrame::onCmdEditDecals(FXObject*, FXSelector, void*) {
    getViewNet()->showViewschemeEditor(true);
    return 1;
}

/****************************************************************************/
