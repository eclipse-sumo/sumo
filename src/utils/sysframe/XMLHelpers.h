/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026 German Aerospace Center (DLR) and others.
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
/// @file    XMLHelpers.h
/// @author  Eclipse SUMO contributors
/// @date    2026
///
// Helpers for writing commonly used XML attributes and elements
/****************************************************************************/
#pragma once
#include <config.h>

#include <utils/common/SUMOVehicleClass.h>

class OutputDevice;
class Parameterised;

class XMLHelpers {
public:
    /// @brief write the parameters of the given object as param tags
    static OutputDevice& writeParams(OutputDevice& device, const Parameterised& params);

    /// @brief writes allowed disallowed attributes if needed
    static OutputDevice& writePermissions(OutputDevice& device, SVCPermissions permissions);

    /// @brief writes the prefer attribute if needed
    static OutputDevice& writePreferences(OutputDevice& device, SVCPermissions preferred);
};
