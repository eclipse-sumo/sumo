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
/// @file    MSNetQuickReloadTest.cpp
/// @author  Mark Colley
///
/****************************************************************************/
#include <config.h>

#include <string>
#include <vector>

#include <gtest/gtest.h>
#include <libsumo/Simulation.h>
#include <microsim/MSNet.h>


class MSNetQuickReloadTest : public testing::TestWithParam<const char*> {
protected:
    void TearDown() override {
        libsumo::Simulation::close();
    }
};

TEST_P(MSNetQuickReloadTest, ReloadsRouteFiles) {
    const std::string fixtures = SUMO_ROUTE_TEST_DIR;
    libsumo::Simulation::load({"-n", fixtures + "/net.net.xml",
                              "-r", fixtures + "/one_edge/input_routes.rou.xml",
                              "--route-steps", GetParam(),
                              "--xml-validation.net", "never",
                              "--no-step-log", "--duration-log.disable"});
    const std::vector<std::string> expected{"0"};
    MSNet* const net = MSNet::getInstance();
    for (int reload = 0; reload < 2; ++reload) {
        libsumo::Simulation::step();
        EXPECT_EQ(expected, libsumo::Simulation::getDepartedIDList());
        net->quickReload();
        EXPECT_EQ(0, libsumo::Simulation::getTime());
    }
    libsumo::Simulation::step();
    EXPECT_EQ(expected, libsumo::Simulation::getDepartedIDList());
}

INSTANTIATE_TEST_SUITE_P(RouteLoading, MSNetQuickReloadTest, testing::Values("0", "-1", "200"));
