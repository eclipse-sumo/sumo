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
/// @file    TLSPenalty.h
/// @author  Jakob Erdmann
/// @date    2026
///
// Helper for computing green-split traffic light penalties from phase plans
/****************************************************************************/
#pragma once
#include <config.h>

#include <string>
#include <vector>
#include "SUMOTime.h"


// ===========================================================================
// struct definitions
// ===========================================================================
/// @brief Minimal phase representation (duration and link state string)
struct TLSPenaltyPhase {
    SUMOTime duration;
    std::string state;
};


/// @brief Per-link red-interval penalty sums and total red durations for one TLS cycle
struct TLSPenaltyData {
    double durationSeconds = 0.0;
    std::vector<double> penaltySum;
    std::vector<double> totalRedDuration;
};


// ===========================================================================
// function declarations
// ===========================================================================
/** @brief Compute per-link red-interval penalty sums and total red durations for a TLS cycle
 *
 * For each link index, sums 0.5 * (red * red + red) over every contiguous red or
 * red-yellow interval in the cycle, merging the final interval with the initial interval
 * when the link is red or red-yellow in phase 0.
 *
 * @param[in] phases Sequence of phase durations and link state strings
 * @param[in] numLinks Number of link indices to evaluate (-1 uses phases.front().state.size())
 * @return Computed cycle duration, per-link penalty sums, and per-link total red durations
 */
TLSPenaltyData computeTLSPenalties(const std::vector<TLSPenaltyPhase>& phases, int numLinks = -1);
