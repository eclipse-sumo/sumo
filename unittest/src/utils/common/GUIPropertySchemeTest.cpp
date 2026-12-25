/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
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
/// @file    GUIPropertySchemeTest.cpp
/// @author  Mark Colley
/// @date    2026-12-25
///
// Tests the placement of the thresholds of recalibrated color schemes
/****************************************************************************/
#include <config.h>

#include <gtest/gtest.h>
#include <utils/gui/settings/GUIPropertyScheme.h>


// ===========================================================================
// test definitions
// ===========================================================================
static double
threshold(double from, double to, int step, bool logScale) {
    return GUIPropertyScheme<RGBColor>::interpolateThreshold(from, to, step, 4, logScale);
}


TEST(GUIPropertyScheme, test_linear_thresholds) {
    EXPECT_DOUBLE_EQ(2500.75, threshold(1, 10000, 1, false));
    EXPECT_DOUBLE_EQ(5000.5, threshold(1, 10000, 2, false));
    EXPECT_DOUBLE_EQ(7500.25, threshold(1, 10000, 3, false));
}


TEST(GUIPropertyScheme, test_logarithmic_thresholds) {
    EXPECT_DOUBLE_EQ(10, threshold(1, 10000, 1, true));
    EXPECT_DOUBLE_EQ(100, threshold(1, 10000, 2, true));
    EXPECT_DOUBLE_EQ(1000, threshold(1, 10000, 3, true));
    // the same values in reverse order, as used below the center of a scale
    EXPECT_DOUBLE_EQ(1000, threshold(10000, 1, 1, true));
}


TEST(GUIPropertyScheme, test_logarithmic_thresholds_nonpositive) {
    // the logarithm of the distance to the first value is used
    EXPECT_DOUBLE_EQ(9, threshold(0, 9999, 1, true));
    EXPECT_DOUBLE_EQ(-9, threshold(0, -9999, 1, true));
    for (const auto& range : std::vector<std::pair<double, double> > {{0, 1}, {-1, 0}, {-100, 100}, {0, 1e6}, {50, -50}}) {
        const double sign = range.first < range.second ? 1 : -1;
        double prev = range.first;
        double prevDiff = 0;
        for (int i = 1; i <= 4; i++) {
            const double value = threshold(range.first, range.second, i, true);
            // strictly monotonic with growing steps
            EXPECT_GT(sign * (value - prev), prevDiff);
            prevDiff = sign * (value - prev);
            prev = value;
        }
        EXPECT_NEAR(range.second, prev, 1e-6);
    }
    EXPECT_DOUBLE_EQ(5, threshold(5, 5, 2, true));
    EXPECT_DOUBLE_EQ(0, threshold(0, 0, 2, true));
}
