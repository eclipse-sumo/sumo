/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2004-2026 German Aerospace Center (DLR) and others.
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
/// @file    ROJTREdge.cpp
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @author  Michael Behrisch
/// @author  Yun-Pang Floetteroed
/// @date    Tue, 20 Jan 2004
///
// An edge the jtr-router may route through
/****************************************************************************/
#include <config.h>

#include <algorithm>
#include <array>
#include <cassert>
#include <numeric>
#include <utils/common/MsgHandler.h>
#include <utils/common/RandHelper.h>
#include <utils/common/SUMOXMLDefinitions.h>
#include <utils/common/StdDefs.h>
#include <utils/common/ToString.h>
#include "ROJTREdge.h"
#include <utils/distribution/RandomDistributor.h>


// ===========================================================================
// static helpers
// ===========================================================================
namespace {
// the turn defaults are given in the order right, straight, left, turnaround
const int TURNAROUND = 3;
// successors without a link direction (TAZ connectors)
const int NO_DIRECTION = -1;

int
getTurnIndex(const std::string& dir) {
    if (dir == toString(LinkDirection::RIGHT) || dir == toString(LinkDirection::PARTRIGHT)) {
        return 0;
    } else if (dir == toString(LinkDirection::STRAIGHT)) {
        return 1;
    } else if (dir == toString(LinkDirection::LEFT) || dir == toString(LinkDirection::PARTLEFT)) {
        return 2;
    } else if (dir == toString(LinkDirection::TURN) || dir == toString(LinkDirection::TURN_LEFTHAND)) {
        return TURNAROUND;
    }
    return NO_DIRECTION;
}
}


// ===========================================================================
// method definitions
// ===========================================================================
ROJTREdge::ROJTREdge(const std::string& id, RONode* from, RONode* to, int index, const int priority, const std::string& type, const std::string& routingType) :
    ROEdge(id, from, to, index, priority, type, routingType),
    mySourceFlows(0)
{}


ROJTREdge::~ROJTREdge() {
    for (FollowerUsageCont::iterator i = myFollowingDefs.begin(); i != myFollowingDefs.end(); ++i) {
        delete (*i).second;
    }
}


void
ROJTREdge::addSuccessor(ROEdge* s, ROEdge* via, std::string dir) {
    ROEdge::addSuccessor(s, via, dir);
    myTurnIndices.emplace(s, getTurnIndex(dir));
    ROJTREdge* js = static_cast<ROJTREdge*>(s);
    if (myFollowingDefs.find(js) == myFollowingDefs.end()) {
        myFollowingDefs[js] = new ValueTimeLine<double>();
    }
}


void
ROJTREdge::addFollowerProbability(ROJTREdge* follower, double begTime,
                                  double endTime, double probability) {
    FollowerUsageCont::iterator i = myFollowingDefs.find(follower);
    if (i == myFollowingDefs.end()) {
        WRITE_ERRORF(TL("The edges '%' and '%' are not connected."), getID(), follower->getID());
        return;
    }
    (*i).second->add(begTime, endTime, probability);
}


ROJTREdge*
ROJTREdge::chooseNext(const ROVehicle* const veh, double time, const std::set<const ROEdge*>& avoid) const {
    // if no usable follower exist, return 0
    //  their probabilities are not yet regarded
    if (myFollowingEdges.size() == 0 || (veh != nullptr && allFollowersProhibit(veh))) {
        return nullptr;
    }
    // gather information about the probabilities at this time
    RandomDistributor<ROJTREdge*> dist;
    // use the loaded definitions, first
    for (FollowerUsageCont::const_iterator i = myFollowingDefs.begin(); i != myFollowingDefs.end(); ++i) {
        if (avoid.count(i->first) == 0) {
            if ((veh == nullptr || !(*i).first->prohibits(veh)) && (*i).second->describesTime(time)) {
                dist.add((*i).first, (*i).second->getValue(time));
            }
        }
    }
    // if no loaded definitions are valid for this time, try to use the defaults
    if (dist.getOverallProb() == 0 && !myTurnDefaults.empty()) {
        const std::vector<double> probs = getDefaultProbs(veh);
        for (int i = 0; i < (int)probs.size(); ++i) {
            if (avoid.count(myFollowingEdges[i]) == 0) {
                dist.add(static_cast<ROJTREdge*>(myFollowingEdges[i]), probs[i]);
            }
        }
    }
    // if still no valid follower exists, return null
    if (dist.getOverallProb() == 0) {
        return nullptr;
    }
    // return one of the possible followers
    return dist.get();
}


void
ROJTREdge::setTurnDefaults(const std::vector<double>& defs) {
    myTurnDefaults = defs;
}


std::vector<double>
ROJTREdge::getDefaultProbs(const ROVehicle* const veh) const {
    const int numFollowers = (int)myFollowingEdges.size();
    const int numDefs = (int)myTurnDefaults.size();
    std::vector<double> probs(numFollowers, 0.);
    std::vector<int> dirs(numFollowers, NO_DIRECTION);
    std::array<int, TURNAROUND + 1> numWithDir{};
    std::vector<int> connectors;
    double connectorSum = 0;
    for (int i = 0; i < numFollowers; ++i) {
        if (veh != nullptr && myFollowingEdges[i]->prohibits(veh)) {
            continue;
        }
        dirs[i] = myTurnIndices.at(myFollowingEdges[i]);
        if (dirs[i] == NO_DIRECTION) {
            // TAZ connectors get their part of the values when these are spread evenly over all followers
            for (int k = i * numDefs; k < (i + 1) * numDefs; ++k) {
                probs[i] += myTurnDefaults[k / numFollowers] / numFollowers;
            }
            connectorSum += probs[i];
            connectors.push_back(i);
        } else {
            numWithDir[dirs[i]]++;
        }
    }
    // the allowed links share what the connectors leave
    std::array<double, TURNAROUND + 1> dirProbs{};
    double linkSum = 0;
    for (int dir = 0; dir < numDefs; ++dir) {
        if (numWithDir[dir] > 0) {
            dirProbs[dir] = myTurnDefaults[dir];
            linkSum += dirProbs[dir];
        }
    }
    if (linkSum == 0) {
        // no allowed direction has a positive value, turn around only if there is no other link
        for (int dir = 0; dir <= TURNAROUND; ++dir) {
            if (dir != TURNAROUND || linkSum == 0) {
                dirProbs[dir] = numWithDir[dir];
                linkSum += dirProbs[dir];
            }
        }
    }
    if (linkSum > 0) {
        const double total = std::accumulate(myTurnDefaults.begin(), myTurnDefaults.end(), 0.);
        const double factor = connectorSum > 0 ? MAX2(0., total - connectorSum) / linkSum : 1.;
        for (int i = 0; i < numFollowers; ++i) {
            if (dirs[i] != NO_DIRECTION) {
                // links with the same direction split its value
                probs[i] = dirProbs[dirs[i]] / numWithDir[dirs[i]] * factor;
            }
        }
    } else if (connectorSum == 0) {
        for (const int i : connectors) {
            probs[i] = 1;
        }
    }
    return probs;
}


/****************************************************************************/
