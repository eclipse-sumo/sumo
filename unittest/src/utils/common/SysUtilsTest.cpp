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
/// @file    SysUtilsTest.cpp
/// @author  Mark Colley
/// @date    2026-12-11
///
/// Tests process output capture.
/****************************************************************************/
#include <config.h>

#include <gtest/gtest.h>
#include <utils/common/SysUtils.h>

#ifdef WIN32
#include <cstdlib>

TEST(SysUtils, quotedCommandOutput) {
    const char* const commandInterpreter = std::getenv("ComSpec");
    ASSERT_NE(nullptr, commandInterpreter);
    const std::string filename = "C:\\Network Folder\\result.net.xml";
    const std::string command = "\"" + std::string(commandInterpreter) + "\" /d /c echo \"" + filename + "\"";
    std::FILE* const pipe = SysUtils::openCommandOutput(command);
    ASSERT_NE(nullptr, pipe);
    char buffer[512];
    std::string output;
    while (std::fgets(buffer, sizeof(buffer), pipe) != nullptr) {
        output += buffer;
    }
    EXPECT_EQ(0, _pclose(pipe)) << output;
    EXPECT_NE(std::string::npos, output.find(filename)) << output;
}
#endif
