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
/// @file    GUIEvent_ChangeDecal.h
/// @author  Mark Colley
/// @date    02.12.2026
///
/// Apply a TraCI decal change on the GUI thread.
/****************************************************************************/
#pragma once
#include "GUIEvent.h"
#include <utils/gui/windows/GUISUMOAbstractView.h>


class GUIEvent_ChangeDecal : public GUIEvent {
public:
    enum class Operation {
        SET,
        REMOVE,
        LAYER
    };

    GUIEvent_ChangeDecal(const std::string& viewID, const GUISUMOAbstractView::Decal& decal, Operation operation)
        : GUIEvent(GUIEventType::CHANGE_DECAL), viewID(viewID), decal(decal), operation(operation) {
    }

    const std::string viewID;
    const GUISUMOAbstractView::Decal decal;
    const Operation operation;
};
