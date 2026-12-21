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
/// @file    GUIDialog_VehicleStops.h
/// @author  Mark Colley
/// @date    Dec 2026
///
/// Dialog for displaying a vehicle's stops
/****************************************************************************/
#pragma once
#include <config.h>

#include <string>
#include <utility>
#include <vector>
#include <utils/foxtools/fxheader.h>
#include <utils/gui/div/GUIPersistentWindowPos.h>
#include <utils/vehicle/SUMOVehicleParameter.h>


// ===========================================================================
// class definitions
// ===========================================================================
/** @brief Displays a snapshot of the vehicle's completed, current, and planned stops. */
class GUIDialog_VehicleStops : public FXDialogBox, public GUIPersistentWindowPos {
public:
    GUIDialog_VehicleStops(FXWindow* owner, const std::string& vehicleID,
                           const std::vector<std::pair<SUMOVehicleParameter::Stop, const char*>>& stops,
                           int nPastStops);

    /// @brief Runs the modal dialog at its last position and size.
    void open();
};
