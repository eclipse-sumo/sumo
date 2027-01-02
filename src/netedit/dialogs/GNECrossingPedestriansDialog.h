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
/// @file    GNECrossingPedestriansDialog.h
/// @author  Mark Colley
/// @date    Dec 2026
///
// Dialog for crossings over edges which permit pedestrians on all lanes
/****************************************************************************/
#pragma once
#include <config.h>

#include "GNEDialog.h"

// ===========================================================================
// class definitions
// ===========================================================================

class GNECrossingPedestriansDialog : public GNEDialog {

public:
    /// @brief available solutions (in the order of the radio buttons)
    enum class Solution {
        PROHIBIT,                   // prohibit pedestrians on the crossed edges
        PROHIBIT_SAME_TYPE,         // same, also on all edges of the same type
        ADD_SIDEWALKS,              // prohibit pedestrians and add sidewalks
        ADD_SIDEWALKS_SAME_TYPE,    // same, also on all edges of the same type
        NONE                        // ignore the problem
    };

    /// @brief Constructor (opens the dialog)
    GNECrossingPedestriansDialog(GNEApplicationWindow* applicationWindow);

    /// @brief destructor
    ~GNECrossingPedestriansDialog();

    /// @brief get the selected solution
    Solution getSolution() const;

    /// @brief run internal test
    void runInternalTest(const InternalTestStep::DialogArgument* dialogArgument) override;

private:
    /// @brief index of the selected radio button
    FXint mySolution = 0;

    /// @brief data target which connects the radio buttons with mySolution
    FXDataTarget mySolutionTarget;

    /// @brief Invalidated copy constructor.
    GNECrossingPedestriansDialog(const GNECrossingPedestriansDialog&) = delete;

    /// @brief Invalidated assignment operator.
    GNECrossingPedestriansDialog& operator=(const GNECrossingPedestriansDialog&) = delete;
};
