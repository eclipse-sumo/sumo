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
/// @file    MSNetTest.cpp
/// @author  Mark Colley
/// @date    2026-12-26
///
// Tests the class MSNet
/****************************************************************************/
#include <config.h>

#include <cstdio>
#include <fstream>
#include <gtest/gtest.h>
#include <utils/options/OptionsCont.h>
#include <utils/vehicle/SUMOVehicleParameter.h>
#include <utils/vehicle/SUMOVTypeParameter.h>
#include <microsim/MSEdge.h>
#include <microsim/MSEventControl.h>
#include <microsim/MSFrame.h>
#include <microsim/MSLane.h>
#include <microsim/MSNet.h>
#include <microsim/MSRoute.h>
#include <microsim/MSVehicle.h>
#include <microsim/MSVehicleControl.h>
#include <microsim/MSVehicleType.h>
#include <microsim/transportables/MSPerson.h>
#include <microsim/transportables/MSStageWaiting.h>


class MSNetTestVehicle : public MSVehicle {
public:
    MSNetTestVehicle(SUMOVehicleParameter* pars, ConstMSRoutePtr route, MSVehicleType* type) :
        MSVehicle(pars, route, type, 1) {}
};


static SUMOVehicleParameter*
makeParameter(const std::string& id) {
    SUMOVehicleParameter* pars = new SUMOVehicleParameter();
    pars->id = id;
    return pars;
}


static MSTransportable::MSTransportablePlan*
makePlan(const MSEdge* edge) {
    return new MSTransportable::MSTransportablePlan({new MSStageWaiting(edge, nullptr, 0, 0, 0, "waiting", true)});
}


/* The base classes report the objects which are listed in a selection file as selected */
TEST(MSNet, test_loadSelection) {
    if (!OptionsCont::getOptions().exists("step-length")) {
        MSFrame::fillOptions();
    }
    MSLane::initRNGs(OptionsCont::getOptions());
    MSNet* net = new MSNet(new MSVehicleControl(), new MSEventControl(), new MSEventControl(), new MSEventControl());
    MSEdge* edge = new MSEdge("listed", 0, SumoXMLEdgeFunc::NORMAL, "", "", "", -1, 0);
    MSEdge* other = new MSEdge("other", 1, SumoXMLEdgeFunc::NORMAL, "", "", "", -1, 0);
    MSLane* lane = new MSLane("listed_0", 10, 1., 100, edge, 0, PositionVector(), SUMO_const_laneWidth, SVCAll, SVCAll, SVCAll, 0, false, "", PositionVector());
    std::vector<MSLane*> lanes({lane});
    edge->initialize(&lanes);
    MSVehicleType* type = MSVehicleType::build(*new SUMOVTypeParameter("t0"));
    ConstMSRoutePtr route = std::make_shared<MSRoute>("route", ConstMSEdgeVector({edge}), true, nullptr, StopParVector());
    MSVehicle* vehicle = new MSNetTestVehicle(makeParameter("v"), route, type);
    MSPerson* person = new MSPerson(makeParameter("p"), type, makePlan(edge), 1);
    MSTransportable* container = new MSTransportable(makeParameter("c"), type, makePlan(edge), false);
    EXPECT_FALSE(vehicle->isSelected());

    const std::string file = "MSNetTest_selection.txt";
    std::ofstream(file) << "edge:listed\nlane:listed_0\nvehicle:v\nperson:p\ncontainer:c\ntlLogic:t\n";
    net->loadSelection(file);
    std::remove(file.c_str());

    EXPECT_TRUE(edge->isSelected());
    EXPECT_TRUE(lane->isSelected());
    EXPECT_TRUE(vehicle->isSelected());
    EXPECT_TRUE(person->isSelected());
    EXPECT_TRUE(container->isSelected());
    EXPECT_TRUE(MSNet::isInSelection("tlLogic", "t"));
    EXPECT_FALSE(other->isSelected());
    EXPECT_FALSE(MSNet::isInSelection("vehicle", "p"));

    delete container;
    delete person;
    delete vehicle;
    delete net;
}
