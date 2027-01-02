/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026 German Aerospace Center (DLR) and others.
// This program and the accompanying materials are made available under the
// terms of the Eclipse Public License 2.0 which is available at
// https://www.eclipse.org/legal/epl-2.0/
// This Source Code may also be made available under the following Secondary
// Licenses when the conditions for such availability set forth in the Eclipse
// Public License, v. 2.0 are satisfied: GNU General Public License, version 2
// or later which is available at
// https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
// SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later
/****************************************************************************/
/// @file    GUIDialog_SimulationInputs.h
/// @author  Mark Colley
/// @date    December 2026
/****************************************************************************/
#pragma once
#include <config.h>

#include <string>
#include <fx.h>


/// @brief Select route and additional files for an unstarted simulation.
class GUIDialog_SimulationInputs : public FXDialogBox {
    FXDECLARE(GUIDialog_SimulationInputs)

public:
    GUIDialog_SimulationInputs(FXWindow* parent, const std::string& routeFiles,
                               const std::string& additionalFiles, const FXString& folder);

    void create() override;

    std::string getRouteFiles() const;
    std::string getAdditionalFiles() const;
    const FXString& getFolder() const;

    long onCmdBrowse(FXObject*, FXSelector, void*);
    long onCmdLoad(FXObject*, FXSelector, void*);

    enum {
        ID_BROWSE_ROUTES = FXDialogBox::ID_LAST,
        ID_BROWSE_ADDITIONALS,
    };

protected:
    GUIDialog_SimulationInputs() = default;

private:
    FXTextField* myRouteFiles = nullptr;
    FXTextField* myAdditionalFiles = nullptr;
    FXString myFolder;
};
