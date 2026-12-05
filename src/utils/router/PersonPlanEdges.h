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
/// @file    PersonPlanEdges.h
/// @date    Dec 2026
/****************************************************************************/
#pragma once
#include <config.h>

#include <algorithm>
#include <cmath>


namespace PersonPlanEdges {

/// @brief Return the position on the next edge for a transfer at the previous arrival junction.
template<class E>
double junctionDepartPos(const E* previous, double arrivalPos, const E* next) {
    const auto* junction = std::abs(arrivalPos) <= POSITION_EPS ? previous->getFromJunction() : nullptr;
    if (std::abs(arrivalPos - previous->getLength()) <= POSITION_EPS) {
        junction = previous->getToJunction();
    }
    if (junction == nullptr) {
        return -1.;
    }
    if (junction == next->getFromJunction()) {
        return 0.;
    }
    return junction == next->getToJunction() ? next->getLength() : -1.;
}

/// @brief Check whether stages meet on the same edge, at a junction, or via a TAZ connector.
template<class E>
bool canContinue(const E* previous, double arrivalPos, const E* next) {
    if (previous == next || previous->getOtherTazConnector() == next || junctionDepartPos(previous, arrivalPos, next) >= 0) {
        return true;
    }
    if (previous->isTazConnector()) {
        const auto& incoming = previous->getPredecessors();
        if (std::find(incoming.begin(), incoming.end(), next) != incoming.end()) {
            return true;
        }
    }
    if (next->isTazConnector()) {
        const auto& outgoing = next->getSuccessors();
        return std::find(outgoing.begin(), outgoing.end(), previous) != outgoing.end();
    }
    return false;
}

}
