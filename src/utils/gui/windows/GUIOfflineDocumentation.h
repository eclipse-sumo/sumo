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
/// @file    GUIOfflineDocumentation.h
///
/****************************************************************************/

#pragma once
#include <utils/foxtools/fxheader.h>

namespace GUIOfflineDocumentation {

inline FXString
findPath(const FXString& prefix, const FXString& sumoHome, bool openFolder) {
    // Windows and wheel installs use the prefix. Other CMake installs use share/sumo.
    const FXString roots[] = {prefix, prefix.empty() ? FXString::null : prefix + "/share/sumo", sumoHome};
    for (const FXString& root : roots) {
        if (!root.empty()) {
            const FXString path = FXPath::absolute(root + (openFolder ? "/docs" : "/docs/userdoc/index.html"));
            if (openFolder ? FXStat::isDirectory(path) : FXStat::isFile(path)) {
                return path;
            }
        }
    }
    return FXString::null;
}

}
