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
/// @file    GUIMessageWindowTest.cpp
/// @brief   Tests for the message window clipboard
/****************************************************************************/
#include <config.h>

#include <gtest/gtest.h>
#include <utils/gui/div/GUIMessageWindow.h>

namespace {
class MessageWindow : public GUIMessageWindow {
public:
    using GUIMessageWindow::GUIMessageWindow;

    const FXString& clipboardText() const {
        return clipped;
    }
};
}

TEST(GUIMessageWindow, copyToolOutput) {
    FXApp app;
    FXMainWindow window(&app, "test");
    // Unrealized widgets keep clipboard data inside FOX.
    MessageWindow owner(&window, nullptr);
    const FXString output("first line\ncaf\xc3\xa9");
    {
        FXText console(&window);
        console.setText(output);
        console.setSelection(2, 3);
        owner.copyToClipboard(console.getText());
        EXPECT_EQ(2, console.getSelStartPos());
        EXPECT_EQ(5, console.getSelEndPos());
    }
    EXPECT_TRUE(owner.hasClipboard());
    EXPECT_STREQ(output.text(), owner.clipboardText().text());
}
