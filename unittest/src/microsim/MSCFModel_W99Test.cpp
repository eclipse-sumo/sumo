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
/// @file    MSCFModel_W99Test.cpp
/// @author  Mark Colley
/// @date    2026-12-31
///
// Tests the W99 car-following model functions
/****************************************************************************/

// ===========================================================================
// included modules
// ===========================================================================
#include <config.h>

#include <gtest/gtest.h>
#include <utils/vehicle/SUMOVTypeParameter.h>
#include <utils/vehicle/SUMOVehicleParameter.h>
#include <utils/options/OptionsCont.h>
#include <microsim/MSGlobals.h>
#include <microsim/MSFrame.h>
#include <microsim/MSVehicleType.h>
#include <microsim/MSVehicle.h>
#include <microsim/MSEdge.h>
#include <microsim/MSRoute.h>
#include <microsim/cfmodels/MSCFModel_W99.h>


namespace {
class MSVehicleW99Mock : public MSVehicle {
public:
    MSVehicleW99Mock(SUMOVehicleParameter* pars, ConstMSRoutePtr route,
                     MSVehicleType* type, const double speedFactor) :
        MSVehicle(pars, route, type, speedFactor) {}

    void setAcceleration(const double accel) {
        myAcceleration = accel;
    }
};
}


class MSCFModel_W99Test : public testing::Test {
protected:
    MSVehicleType* type = nullptr;
    SUMOVehicleParameter* defs = nullptr;
    MSVehicleW99Mock* veh = nullptr;
    ConstMSRoutePtr route;
    MSEdge* dummyEdge = nullptr;
    MSLane* dummyLane = nullptr;

    void SetUp() override {
        if (!OptionsCont::getOptions().exists("step-length")) {
            MSFrame::fillOptions();
        }
        MSLane::initRNGs(OptionsCont::getOptions());
        MSGlobals::gUnitTests = true;
        MSGlobals::gComputeLC = false;
        defs = new SUMOVehicleParameter();
        defs->departLaneProcedure = DepartLaneDefinition::GIVEN;
        SUMOVTypeParameter typeDefs("w99_test");
        typeDefs.cfModel = SUMO_TAG_CF_W99;
        ConstMSEdgeVector edges;
        dummyEdge = new MSEdge("dummy_w99", 0, SumoXMLEdgeFunc::NORMAL, "", "", "", -1, 0);
        dummyLane = new MSLane("dummy_w99_0", 50 / 3.6, 1., 100, dummyEdge, 0, PositionVector(), SUMO_const_laneWidth, SVCAll, SVCAll, SVCAll, 0, false, "", PositionVector());
        std::vector<MSLane*>* lanes = new std::vector<MSLane*>();
        lanes->push_back(dummyLane);
        dummyEdge->initialize(lanes);
        edges.push_back(dummyEdge);
        route = std::make_shared<MSRoute>("dummyRouteW99", edges, true, nullptr, defs->stops);
        MSGlobals::gActionStepLength = DELTA_T;
        type = MSVehicleType::build(typeDefs);
        veh = new MSVehicleW99Mock(defs, route, type, 1);
        veh->setTentativeLaneAndPosition(dummyLane, 0);
        veh->initDevices();
    }

    void TearDown() override {
        MSGlobals::gComputeLC = false;
        delete veh;
        delete type;
        route.reset();
        delete dummyEdge;
        delete dummyLane;
    }
};


TEST_F(MSCFModel_W99Test, test_method_getSecureGap_respects_sdxc) {
    // W99 must reserve at least cc1 * speed both normally and under lane-change braking (#12108, #12224)
    const MSCFModel& m = type->getCarFollowModel();
    const double cc1 = m.getHeadwayTime();
    for (const bool computeLC : {false, true}) {
        MSGlobals::gComputeLC = computeLC;
        veh->setAcceleration(computeLC ? -2.0 : 0.0);
        for (double v = 0; v <= 25; v += 2.5) {
            for (double u = 0; u <= 25; u += 2.5) {
                const double sg = m.getSecureGap(veh, nullptr, v, u, m.getMaxDecel());
                EXPECT_GE(sg, cc1 * v - 1e-9);
                const double vFollow = m.followSpeed(veh, v, sg, u, m.getMaxDecel(), nullptr);
                EXPECT_GE(vFollow, 0.0);
                EXPECT_GE(sg + SPEED2DIST(u) - SPEED2DIST(vFollow), -type->getMinGap() * 0.1);
            }
        }
    }
}


TEST_F(MSCFModel_W99Test, test_method_getSecureGap_zero_cc1_fallback) {
    // With cc1 == 0, getSecureGap safely falls back to MSCFModel::getSecureGap
    SUMOVTypeParameter zeroCC1Defs("w99_zero_cc1");
    zeroCC1Defs.cfModel = SUMO_TAG_CF_W99;
    zeroCC1Defs.cfParameter[SUMO_ATTR_CF_W99_CC1] = "0";
    MSVehicleType* zeroType = MSVehicleType::build(zeroCC1Defs);
    const MSCFModel& m = zeroType->getCarFollowModel();
    const double expected = m.MSCFModel::getSecureGap(veh, nullptr, 15.0, 5.0, m.getMaxDecel());
    const double actual = m.getSecureGap(veh, nullptr, 15.0, 5.0, m.getMaxDecel());
    EXPECT_DOUBLE_EQ(actual, expected);
    EXPECT_GE(m.getSecureGap(veh, nullptr, 10.0, 20.0, m.getMaxDecel()), 0.0);
    delete zeroType;
}


TEST_F(MSCFModel_W99Test, test_followSpeed_minGapViolation_preservesCollisionGuard) {
    // When gap2pred <= 0 (dx <= cc0) and the vehicle is closing on a moving leader,
    // status=1 must not weaken the #10472 collision prevention deceleration (#12224)
    const MSCFModel& m = type->getCarFollowModel();
    const double speed = 10.0;
    const double predSpeed = 8.0;
    const double gap2pred = -0.05; // dx = cc0 - 0.05 <= cc0
    const double vFollow = m.followSpeed(veh, speed, gap2pred, predSpeed, m.getMaxDecel(), nullptr);
    // Expected deceleration reaches W99 emergency bound (-10 + 0.5 * sqrt(speed)), not mild 0.5*(dv - sdvo)
    EXPECT_LE(SPEED2ACCEL(vFollow - speed), -5.0);
}
