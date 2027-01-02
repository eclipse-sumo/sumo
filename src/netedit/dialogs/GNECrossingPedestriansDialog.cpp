/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
/// @file    GNECrossingPedestriansDialog.cpp
/// @author  Mark Colley
/// @date    Dec 2026
///
// Dialog for crossings over edges which permit pedestrians on all lanes
/****************************************************************************/
#include <config.h>

#include <algorithm>
#include <utils/common/MsgHandler.h>
#include <utils/common/Translation.h>
#include <utils/gui/div/GUIDesigns.h>

#include "GNECrossingPedestriansDialog.h"

// ===========================================================================
// member method definitions
// ===========================================================================

GNECrossingPedestriansDialog::GNECrossingPedestriansDialog(GNEApplicationWindow* applicationWindow) :
    GNEDialog(applicationWindow, TL("Pedestrians on crossed edges"), GUIIcon::QUESTION_SMALL, DialogType::CROSSING_PEDESTRIANS,
              GNEDialog::Buttons::ACCEPT_CANCEL, GNEDialog::OpenType::MODAL, ResizeMode::STATIC),
    mySolutionTarget(mySolution) {
    auto infoFrame = new FXVerticalFrame(myContentFrame, LAYOUT_FILL_X | LAYOUT_FILL_Y, 0, 0, 0, 0, 10, 10, 10, 10);
    new FXLabel(infoFrame, TL("Crossings must be used together with lanes that prohibit pedestrians"), nullptr, JUSTIFY_LEFT);
    // one radio button for every value of Solution
    const std::vector<std::string> solutions = {
        TL("Prohibit pedestrians on all lanes of the crossed edges"),
        TL("Prohibit pedestrians on all lanes of the crossed edges (also apply to all edges of the same type)"),
        TL("Prohibit pedestrians on all lanes of the crossed edges and add sidewalks"),
        TL("Prohibit pedestrians on all lanes of the crossed edges and add sidewalks (also apply to all edges of the same type)"),
        TL("Ignore")
    };
    for (int i = 0; i < (int)solutions.size(); i++) {
        GUIDesigns::buildFXRadioButton(infoFrame, solutions[i], "", "", &mySolutionTarget, FXDataTarget::ID_OPTION + i);
    }
    // open modal dialog
    openDialog();
}


GNECrossingPedestriansDialog::~GNECrossingPedestriansDialog() {
}


GNECrossingPedestriansDialog::Solution
GNECrossingPedestriansDialog::getSolution() const {
    return static_cast<Solution>(mySolution);
}


void
GNECrossingPedestriansDialog::runInternalTest(const InternalTestStep::DialogArgument* dialogArgument) {
    const std::vector<std::string> solutions = {"prohibit", "prohibitSameType", "addSidewalks", "addSidewalksSameType", "ignore"};
    const auto it = std::find(solutions.begin(), solutions.end(), dialogArgument->getCustomAction());
    if (it == solutions.end()) {
        WRITE_ERRORF("Invalid solution '%' for crossing pedestrians dialog", dialogArgument->getCustomAction());
    } else {
        mySolution = (FXint)std::distance(solutions.begin(), it);
    }
}

/****************************************************************************/
