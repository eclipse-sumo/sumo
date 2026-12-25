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
/// @file    XMLHelpersTest.cpp
/// @author  Jakob Erdmann
/// @date    2026
///
// Helpers for writing commonly used XML attributes and elements
/****************************************************************************/
#include <config.h>

#include <gtest/gtest.h>
#include <utils/common/Parameterised.h>
#include <utils/sysframe/XMLHelpers.h>

#include <utils/iodevices/OutputDeviceMock.h>


TEST(XMLHelpers, writeParams) {
    OutputDeviceMock device;
    Parameterised params;
    params.setParameter("key", "value");

    EXPECT_EQ(&device, &XMLHelpers::writeParams(device, params));
    EXPECT_NE(std::string::npos, device.getString().find("<param key=\"key\" value=\"value\"/>"));
}


TEST(XMLHelpers, writePermissionsAndPreferences) {
    OutputDeviceMock device;

    EXPECT_EQ(&device, &XMLHelpers::writePermissions(device, SVC_PASSENGER));
    EXPECT_NE(std::string::npos, device.getString().find("allow=\"passenger\""));

    OutputDeviceMock preferences;
    EXPECT_EQ(&preferences, &XMLHelpers::writePreferences(preferences, SVC_PASSENGER));
    EXPECT_NE(std::string::npos, preferences.getString().find("prefer=\"passenger\""));
}
