/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
/// @file    MOVESOpMode.h
/// @author  Justin Stewart
/// @date    Nov 2026
///
// MOVES operating-mode assignment (port of tools/emissions/moves/opmode.py)
/****************************************************************************/
#pragma once
#include <config.h>


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class MOVESOpMode
 * @brief The per-second MOVES running operating-mode rules (design spec 5.4).
 *
 * Speeds and speed differences are in mph and mph/s, slopes in radians.
 */
class MOVESOpMode {
public:
    /// @brief the vehicle's road-load coefficients (MOVES sourceUseTypePhysics)
    struct Physics {
        double A;
        double B;
        double C;
        double mass;
        double fixedMassFactor;
    };

    /// @brief the mode for a stopped vehicle; exhaust rates treat it as idle (mode 1)
    static const int STOPPED = 501;

    /// @brief the At term contributed by the road grade, in mph/s
    static double gradeTerm(const double slope);

    /** @brief Returns the operating mode of one second
     * @param[in] speed the speed in mph
     * @param[in] dv the speed change over the second in mph/s (0 if there is no earlier second)
     * @param[in] at0 At of this second: dv plus the grade term (0 if there is no earlier second)
     * @param[in] at1 At of the previous second (0 if missing)
     * @param[in] at2 At of the second before (0 if missing)
     * @param[in] slope the road slope in radians
     * @param[in] phys the road-load coefficients
     * @return 501, 1, 0, or a speed/VSP bin mode (11-16, 21-30 without 26, 33-40 without 36)
     */
    static int assign(const double speed, const double dv, const double at0, const double at1, const double at2,
                      const double slope, const Physics& phys);

    /** @brief Returns the mode for a state without history: dv = the given acceleration for one second, At1 = At2 = 0
     * @param[in] speed the speed in mph
     * @param[in] dv the speed change over one second in mph/s
     * @param[in] slope the road slope in radians
     * @param[in] phys the road-load coefficients
     */
    static int assignStateless(const double speed, const double dv, const double slope, const Physics& phys);

    /// @brief the tire-wear mode of a stopped vehicle
    static const int TIRE_STOPPED = 400;

    /** @brief Returns the tire-wear operating mode of one second (operatingMode 400-416)
     * @param[in] speed the speed in mph
     * @return 400 for a stopped vehicle, else 401-416 by the 5 mph speed bands (lower edge inclusive)
     * @note The band follows the instantaneous speed of each second, a deliberate choice: constant-speed links agree
     * with MOVES, a MOVES drive-schedule link applies one band from its mean speed to every second (so it also books
     * tire wear while stood in a queue; SUMO is 3-9 % below on the phase 1 traces). 0 < v < 0.1 mph is band 401.
     */
    static int tireMode(const double speed);

    /// @brief the mode used for exhaust rates: a stopped vehicle counts as idling
    static int exhaustMode(const int mode) {
        return mode == STOPPED ? 1 : mode;
    }

    /// @brief metres per second in one mph
    static const double MPH;
};
