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
/// @file    MFXUtilsTest.cpp
/// @brief   Tests for shared GUI command line handling
/****************************************************************************/
#include <config.h>

#include <gtest/gtest.h>
#include <utils/foxtools/MFXUtils.h>


TEST(MFXUtils, windowGeometryDoesNotRequireAnInputFile) {
    const char* empty[] = {"gui"};
    const char* size[] = {"gui", "--window-size", "800,600"};
    const char* position[] = {"gui", "--window-pos=-12,20"};
    const char* separate[] = {"gui", "--window-size", "800,600", "--window-pos", "12,20"};
    const char* assigned[] = {"gui", "--window-pos=-1,0", "--window-size=800,600"};
    EXPECT_TRUE(MFXUtils::onlyWindowGeometryOptions(ARRAYNUMBER(empty), empty));
    EXPECT_TRUE(MFXUtils::onlyWindowGeometryOptions(ARRAYNUMBER(size), size));
    EXPECT_TRUE(MFXUtils::onlyWindowGeometryOptions(ARRAYNUMBER(position), position));
    EXPECT_TRUE(MFXUtils::onlyWindowGeometryOptions(ARRAYNUMBER(separate), separate));
    EXPECT_TRUE(MFXUtils::onlyWindowGeometryOptions(ARRAYNUMBER(assigned), assigned));
}


TEST(MFXUtils, explicitInputsAndOtherOptionsStillStartTheLoader) {
    const char* config[] = {"gui", "--window-size=800,600", "-c", "missing.xml"};
    const char* net[] = {"gui", "-n", "example.net.xml", "--window-pos", "12,20"};
    const char* quit[] = {"gui", "--window-size", "800,600", "--quit-on-end"};
    const char* quitOnFail[] = {"gui", "--window-pos=12,20", "--quit-on-fail"};
    const char* positional[] = {"gui", "example.net.xml"};
    EXPECT_FALSE(MFXUtils::onlyWindowGeometryOptions(ARRAYNUMBER(config), config));
    EXPECT_FALSE(MFXUtils::onlyWindowGeometryOptions(ARRAYNUMBER(net), net));
    EXPECT_FALSE(MFXUtils::onlyWindowGeometryOptions(ARRAYNUMBER(quit), quit));
    EXPECT_FALSE(MFXUtils::onlyWindowGeometryOptions(ARRAYNUMBER(quitOnFail), quitOnFail));
    EXPECT_FALSE(MFXUtils::onlyWindowGeometryOptions(ARRAYNUMBER(positional), positional));
}
