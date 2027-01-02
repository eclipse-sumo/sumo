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
/// @file    TLSPenalty.cpp
/// @author  Jakob Erdmann
/// @date    2026
///
// Helper for computing green-split traffic light penalties from phase plans
/****************************************************************************/
#include <config.h>

#include "SUMOXMLDefinitions.h"
#include "TLSPenalty.h"


// ===========================================================================
// function definitions
// ===========================================================================
TLSPenaltyData
computeTLSPenalties(const std::vector<TLSPenaltyPhase>& phases, int numLinks) {
    TLSPenaltyData result;
    if (phases.empty()) {
        return result;
    }
    if (numLinks < 0) {
        numLinks = (int)phases.front().state.size();
    }
    if (numLinks <= 0) {
        return result;
    }
    SUMOTime duration = 0;
    std::vector<double> firstRedDuration(numLinks, 0.0);
    std::vector<double> redDuration(numLinks, 0.0);
    result.totalRedDuration.assign(numLinks, 0.0);
    result.penaltySum.assign(numLinks, 0.0);
    const std::string& firstState = phases.front().state;
    for (int i = 0; i < (int)phases.size(); ++i) {
        const std::string& state = phases[i].state;
        duration += phases[i].duration;
        const double phaseDuration = STEPS2TIME(phases[i].duration);
        for (int j = 0; j < numLinks; ++j) {
            if (j >= (int)state.size()) {
                continue;
            }
            double& red = redDuration[j];
            if ((LinkState)state[j] == LINKSTATE_TL_RED
                    || (LinkState)state[j] == LINKSTATE_TL_REDYELLOW) {
                red += phaseDuration;
                result.totalRedDuration[j] += phaseDuration;
            } else if (red > 0) {
                if (firstRedDuration[j] == 0 && j < (int)firstState.size()
                        && ((LinkState)firstState[j] == LINKSTATE_TL_RED
                            || (LinkState)firstState[j] == LINKSTATE_TL_REDYELLOW)) {
                    // red since the first phase: store for handling wrap-around
                    firstRedDuration[j] = red;
                } else {
                    // vehicle may arrive in any second of the red duration
                    // compute the sum over [0,red]
                    result.penaltySum[j] += 0.5 * (red * red + red);
                }
                red = 0;
            }
        }
    }
    // final phase and wrap-around to first phase
    for (int j = 0; j < numLinks; ++j) {
        const double red = redDuration[j] + firstRedDuration[j];
        if (red > 0) {
            result.penaltySum[j] += 0.5 * (red * red + red);
        }
    }
    result.durationSeconds = STEPS2TIME(duration);
    return result;
}
