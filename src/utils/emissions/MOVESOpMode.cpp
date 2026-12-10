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
/// @file    MOVESOpMode.cpp
/// @author  Justin Stewart
/// @date    Nov 2026
///
// MOVES operating-mode assignment (port of tools/emissions/moves/opmode.py)
/****************************************************************************/
#include <config.h>

#include <cmath>
#include <limits>

#include "MOVESOpMode.h"


// ===========================================================================
// static definitions
// ===========================================================================
const double MOVESOpMode::MPH = 0.44704;

namespace {
const double GRAVITY = 9.81;

struct VSPBin {
    double lower; // inclusive lower VSP edge
    int mode;
};

struct SpeedClass {
    double lower; // inclusive lower speed edge in mph
    int numBins;
    VSPBin bins[9];
};

/// @brief the lower speed edges [mph] of the tire-wear modes 402 to 416 (401 is any lower moving speed)
const double TIRE_EDGES[] = {2.5, 7.5, 12.5, 17.5, 22.5, 27.5, 32.5, 37.5, 42.5, 47.5, 52.5, 57.5, 62.5, 67.5, 72.5};

const double NEG_INF = -std::numeric_limits<double>::infinity();

const SpeedClass SPEED_CLASSES[] = {
    {1., 6, {{NEG_INF, 11}, {0., 12}, {3., 13}, {6., 14}, {9., 15}, {12., 16}}},
    {25., 9, {{NEG_INF, 21}, {0., 22}, {3., 23}, {6., 24}, {9., 25}, {12., 27}, {18., 28}, {24., 29}, {30., 30}}},
    {50., 6, {{NEG_INF, 33}, {6., 35}, {12., 37}, {18., 38}, {24., 39}, {30., 40}}}
};
}


// ===========================================================================
// method definitions
// ===========================================================================
double
MOVESOpMode::gradeTerm(const double slope) {
    return GRAVITY / MPH * std::sin(slope);
}


int
MOVESOpMode::assign(const double speed, const double dv, const double at0, const double at1, const double at2,
                    const double slope, const Physics& phys) {
    if (speed == 0.) {
        return STOPPED;
    }
    if (speed < 1.) {
        return 1;
    }
    if (at0 <= -2. || (at0 < -1. && at1 < -1. && at2 < -1.)) {
        return 0;
    }
    const double vm = speed * MPH;
    const double vsp = (vm * (phys.A + vm * (phys.B + phys.C * vm)) + phys.mass * vm * dv * MPH
                        + phys.mass * GRAVITY * std::sin(slope) * vm) / phys.fixedMassFactor;
    const SpeedClass* sc = nullptr;
    for (const SpeedClass& c : SPEED_CLASSES) {
        if (speed >= c.lower) {
            sc = &c;
        }
    }
    int mode = sc->bins[0].mode;
    for (int i = 0; i < sc->numBins; i++) {
        if (vsp >= sc->bins[i].lower) {
            mode = sc->bins[i].mode;
        }
    }
    return mode;
}


int
MOVESOpMode::assignStateless(const double speed, const double dv, const double slope, const Physics& phys) {
    return assign(speed, dv, dv + gradeTerm(slope), 0., 0., slope, phys);
}


int
MOVESOpMode::tireMode(const double speed) {
    if (speed == 0.) {
        return TIRE_STOPPED;
    }
    int mode = TIRE_STOPPED + 1;
    for (const double edge : TIRE_EDGES) {
        if (speed >= edge) {
            mode++;
        }
    }
    return mode;
}


/****************************************************************************/
