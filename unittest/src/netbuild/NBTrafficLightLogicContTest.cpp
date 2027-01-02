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
/// @file    NBTrafficLightLogicContTest.cpp
/// @author  Mark Colley
/// @date    2026-12-25
///
// Tests the class NBTrafficLightLogicCont
/****************************************************************************/
#include <config.h>

#include <gtest/gtest.h>
#include <netbuild/NBOwnTLDef.h>
#include <netbuild/NBTrafficLightLogicCont.h>


/* Test that 'extract' releases the id together with the last program*/
TEST(NBTrafficLightLogicCont, test_method_extract) {
    NBTrafficLightLogicCont tllc;
    NBTrafficLightDefinition* first = new NBOwnTLDef("custom", 0, TrafficLightType::STATIC);
    NBTrafficLightDefinition* second = new NBOwnTLDef("custom", 0, TrafficLightType::STATIC);
    second->setProgramID("1");
    tllc.insert(first);
    tllc.insert(second);

    tllc.extract(first);
    EXPECT_TRUE(tllc.exist("custom", false));
    tllc.extract(second);
    EXPECT_FALSE(tllc.exist("custom", false));
}
