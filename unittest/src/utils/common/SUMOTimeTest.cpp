/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026 German Aerospace Center (DLR) and others.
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
/// @file    SUMOTimeTest.cpp
/// @brief   Simulation time parsing and formatting
/****************************************************************************/
#include <config.h>

#include <gtest/gtest.h>
#include <utils/common/SUMOTime.h>


TEST(SUMOTime, maximumRoundTrip) {
    EXPECT_EQ("max", time2string(SUMOTime_MAX, false));
    EXPECT_EQ("max", time2string(SUMOTime_MAX, true));
    EXPECT_TRUE(isTime("max"));
    EXPECT_EQ(SUMOTime_MAX, string2time("max"));
    EXPECT_EQ(SUMOTime_MAX, string2time("9223372036854774.807"));
    EXPECT_EQ(SUMOTime_MAX, string2time("106751991167:07:12:54.807"));
    EXPECT_NE("max", time2string(SUMOTime_MAX - 1, false));
    EXPECT_NE("max", time2string(SUMOTime_MIN, true));
}


TEST(SUMOTime, maximumIsACompleteTime) {
    EXPECT_FALSE(isTime("max:00:00"));
    EXPECT_THROW(string2time("max:00:00"), NumberFormatException);
    EXPECT_FALSE(isTime("00:00:max"));
    EXPECT_THROW(string2time("00:00:max"), NumberFormatException);
    EXPECT_EQ(3723000, string2time("01:02:03"));
    EXPECT_TRUE(isTime("01:02:03.125"));
    EXPECT_EQ(3723125, string2time("01:02:03.125"));
}


TEST(SUMOTime, addingAnIndefiniteDuration) {
    EXPECT_EQ(2500, addDuration(2000, 500));
    EXPECT_EQ(1500, addDuration(2000, -500));
    EXPECT_EQ(SUMOTime_MAX, addDuration(10000, SUMOTime_MAX));
    EXPECT_EQ(SUMOTime_MAX, addDuration(SUMOTime_MAX, 10000));
    EXPECT_EQ(SUMOTime_MAX, addDuration(SUMOTime_MAX - 10, 20));
    EXPECT_EQ(SUMOTime_MIN, addDuration(SUMOTime_MIN + 10, -20));
}
