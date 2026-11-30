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
/// @file    ToStringTest.cpp

#include <config.h>
#include <gtest/gtest.h>
#include <utils/common/ToString.h>
#include <cfenv>
#include <limits>
#include <locale>


#ifndef HAVE_FMT
namespace {

class CommaDecimalPoint : public std::numpunct<char> {
protected:
    char do_decimal_point() const override {
        return ',';
    }
};


std::string
fixedStreamString(double value, std::streamsize precision) {
    std::ostringstream stream;
    stream << std::fixed << std::setprecision(precision) << value;
    return stream.str();
}

}


TEST(ToString, doubleMatchesFixedStream) {
    const double values[] = {
        0.0, -0.0, 1.125, -1.125, 1.375, -1.375, 600000.123456,
        std::numeric_limits<double>::denorm_min(), std::numeric_limits<double>::max(),
        std::numeric_limits<double>::infinity(), -std::numeric_limits<double>::infinity(),
        std::numeric_limits<double>::quiet_NaN()
    };
    for (double value : values) {
        for (int precision : {-1, 0, 2, 6, 32, 33}) {
            EXPECT_EQ(fixedStreamString(value, precision), toString(value, precision));
        }
    }
}


TEST(ToString, doubleHonorsGlobalLocale) {
    const std::locale original = std::locale::global(std::locale(std::locale::classic(), new CommaDecimalPoint));
    const std::string converted = toString(1.125, 3);
    std::locale::global(original);
    EXPECT_EQ("1,125", converted);
}


TEST(ToString, doubleHonorsRoundingMode) {
    const int original = std::fegetround();
    ASSERT_EQ(0, std::fesetround(FE_DOWNWARD));
    const std::string expected = fixedStreamString(1.375, 2);
    const std::string converted = toString(1.375, 2);
    ASSERT_EQ(0, std::fesetround(original));
    EXPECT_EQ(expected, converted);
}
#endif
