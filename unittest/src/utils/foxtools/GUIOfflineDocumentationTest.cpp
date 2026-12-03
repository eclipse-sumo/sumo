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
/// @file    GUIOfflineDocumentationTest.cpp
///
/****************************************************************************/

#include <config.h>

#include <gtest/gtest.h>
#include <utils/gui/windows/GUIOfflineDocumentation.h>

class GUIOfflineDocumentationTest : public testing::Test {
protected:
    void SetUp() override {
        const FXString root = FXPath::unique(FXSystem::getTempDirectory() + "/sumo offline docs");
        ASSERT_TRUE(FXDir::create(root));
        myRoot = root;
        ASSERT_TRUE(FXDir::create(myRoot + "/docs"));
        ASSERT_TRUE(FXDir::create(myRoot + "/docs/userdoc"));
    }

    void TearDown() override {
        if (myRoot.empty()) {
            return;
        }
        FXDir::remove(myRoot + "/share/sumo/docs");
        FXDir::remove(myRoot + "/share/sumo");
        FXDir::remove(myRoot + "/share");
        FXFile::remove(myRoot + "/docs/userdoc/index.html");
        FXDir::remove(myRoot + "/docs/userdoc");
        FXDir::remove(myRoot + "/docs");
        FXDir::remove(myRoot);
    }

    FXString myRoot;
};

TEST_F(GUIOfflineDocumentationTest, findManualAndFolder) {
    EXPECT_TRUE(GUIOfflineDocumentation::findPath(myRoot, "", false).empty());
    const FXString folder = FXPath::absolute(myRoot + "/docs");
    EXPECT_EQ(folder, GUIOfflineDocumentation::findPath(myRoot, "", true));

    const FXString manual = FXPath::absolute(myRoot + "/docs/userdoc/index.html");
    ASSERT_TRUE(FXFile::create(manual));
    EXPECT_EQ(manual, GUIOfflineDocumentation::findPath(myRoot, "", false));
    EXPECT_EQ(manual, GUIOfflineDocumentation::findPath(myRoot + "/missing", myRoot, false));
}

TEST_F(GUIOfflineDocumentationTest, preferDocsFromTheRunningInstallation) {
    ASSERT_TRUE(FXDir::create(myRoot + "/share"));
    ASSERT_TRUE(FXDir::create(myRoot + "/share/sumo"));
    ASSERT_TRUE(FXDir::create(myRoot + "/share/sumo/docs"));
    EXPECT_EQ(FXPath::absolute(myRoot + "/docs"), GUIOfflineDocumentation::findPath(myRoot, myRoot + "/share/sumo", true));
    ASSERT_TRUE(FXDir::remove(myRoot + "/docs/userdoc"));
    ASSERT_TRUE(FXDir::remove(myRoot + "/docs"));
    EXPECT_EQ(FXPath::absolute(myRoot + "/share/sumo/docs"), GUIOfflineDocumentation::findPath(myRoot, "", true));
}
