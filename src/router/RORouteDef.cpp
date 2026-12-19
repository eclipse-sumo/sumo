/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2002-2026 German Aerospace Center (DLR) and others.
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
/// @file    RORouteDef.cpp
/// @author  Daniel Krajzewicz
/// @author  Michael Behrisch
/// @author  Jakob Erdmann
/// @date    Sept 2002
///
// Base class for a vehicle's route definition
/****************************************************************************/
#include <config.h>

#include <string>
#include <iterator>
#include <algorithm>
#include <utility>
#include <utils/common/StringUtils.h>
#include <utils/common/ToString.h>
#include <utils/common/Named.h>
#include <utils/common/StringUtils.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/RandHelper.h>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/options/OptionsCont.h>
#include "ROEdge.h"
#include "RORoute.h"
#include <utils/router/SUMOAbstractRouter.h>
#include <utils/router/RouteCostCalculator.h>
#include "RORouteDef.h"
#include "ROVehicle.h"

// ===========================================================================
// static members
// ===========================================================================
bool RORouteDef::myUsingJTRR(false);
bool RORouteDef::mySkipNewRoutes(false);

// ===========================================================================
// helper functions
// ===========================================================================
namespace {

bool
connectRepairEdges(SUMOAbstractRouter<ROEdge, ROVehicle>& router,
                   const ROEdge* from, double fromPos, const ROEdge* to, double toPos,
                   const ROVehicle& veh, SUMOTime begin, ConstROEdgeVector& result) {
    if (fromPos >= 0 && toPos >= 0) {
        return router.compute(from, fromPos, to, toPos, &veh, begin, result, true);
    }
    return router.compute(from, to, &veh, begin, result, true);
}


bool
repairBetweenAnchors(SUMOAbstractRouter<ROEdge, ROVehicle>& router,
                     SUMOTime begin, const ROVehicle& veh, const ConstROEdgeVector& targets,
                     size_t first, size_t last, const ROVehicle::Mandatory& from,
                     const ROVehicle::Mandatory& to, double factor, ConstROEdgeVector& result) {
    ConstROEdgeVector section{from.edge};
    std::vector<size_t> inputEdgeIndices{0};
    ConstROEdgeVector direct;
    double limit = 0;
    // A stop upstream of the previous stop on the same edge requires a loop.
    const bool loop = from.edge == to.edge && from.pos >= 0 && to.pos >= 0 && from.pos > to.pos;
    if (first == last && loop) {
        if (from.isJump) {
            result.push_back(to.edge);
            return true;
        }
        if (!connectRepairEdges(router, from.edge, from.pos, to.edge, to.pos, veh, begin, direct)) {
            return false;
        }
        result.insert(result.end(), direct.begin() + 1, direct.end());
        return true;
    }
    for (size_t i = first + 1; i <= last; ++i) {
        const ROEdge* const prev = section.back();
        const ROEdge* const next = targets[i];
        if (prev->isConnectedTo(*next, veh.getVClass())
                && (!isRailway(veh.getVClass()) || prev->getBidiEdge() != next)) {
            section.push_back(next);
            inputEdgeIndices.push_back(section.size() - 1);
            continue;
        }
        if (from.isJump) {
            section.push_back(to.edge);
            break;
        }
        if (direct.empty()) {
            if (!connectRepairEdges(router, from.edge, from.pos, to.edge, to.pos, veh, begin, direct)) {
                return false;
            }
            if (factor > 0) {
                limit = factor * router.recomputeCosts(direct, &veh, begin);
            }
        }
        if (factor == 0) {
            section.swap(direct);
            break;
        }

        size_t left = inputEdgeIndices.size() - 1;
        size_t right = i;
        while (left != 0 || right != last) {
            ConstROEdgeVector connection;
            if (connectRepairEdges(router,
                                   section[inputEdgeIndices[left]], left == 0 ? from.pos : -1,
                                   targets[right], right == last ? to.pos : -1,
                                   veh, begin, connection)
                    && router.recomputeCosts(connection, &veh, begin) <= limit) {
                section.resize(inputEdgeIndices[left]);
                section.insert(section.end(), connection.begin(), connection.end());
                inputEdgeIndices.resize(left + 1);
                inputEdgeIndices.push_back(section.size() - 1);
                i = right;
                break;
            }
            if (left > 0) {
                --left;
            }
            if (right < last) {
                ++right;
            }
        }
        if (left == 0 && right == last) {
            section.swap(direct);
            break;
        }
    }
    result.insert(result.end(), section.begin() + 1, section.end());
    return true;
}


bool
repairWithAnchorDetour(SUMOAbstractRouter<ROEdge, ROVehicle>& router,
                       SUMOTime begin, const ROVehicle& veh, ConstROEdgeVector targets,
                       const std::vector<ROVehicle::Mandatory>& mandatory, double factor,
                       ConstROEdgeVector& result, MsgHandler* mh) {
    std::vector<size_t> anchors{0};
    for (size_t i = 1; i + 1 < mandatory.size(); ++i) {
        auto start = targets.begin() + anchors.back();
        if (mandatory[i].edge == *start && mandatory[i].pos >= 0 && mandatory[i].pos < mandatory[i - 1].pos) {
            ++start;
        }
        const auto found = std::find(start, targets.end(), mandatory[i].edge);
        if (found == targets.end()) {
            // A mandatory edge can be outside an explicit route. Connect the mandatory sequence in that case.
            targets.clear();
            anchors.clear();
            for (const auto& anchor : mandatory) {
                anchors.push_back(targets.size());
                targets.push_back(anchor.edge);
            }
            break;
        }
        anchors.push_back(found - targets.begin());
    }
    if (anchors.size() < mandatory.size()) {
        anchors.push_back(targets.size() - 1);
    }

    result.push_back(mandatory.front().edge);
    for (size_t i = 1; i < mandatory.size(); ++i) {
        if (!repairBetweenAnchors(router, begin, veh, targets, anchors[i - 1], anchors[i],
                                  mandatory[i - 1], mandatory[i], factor, result)) {
            mh->informf(TL("Mandatory edge '%' not reachable by vehicle '%'."), mandatory[i].edge->getID(), veh.getID());
            return false;
        }
    }
    return true;
}

bool
checkStopConsistency(const ROVehicle& veh, const ConstROEdgeVector& edges, MsgHandler* mh) {
    if (veh.getParameter().via.size() > 0 && veh.getParameter().stops.size() > 0) {
        // check consistency of stops and vias
        auto it = edges.begin();
        const RONet* net = RONet::getInstance();
        for (const auto& stop : veh.getParameter().stops) {
            const ROEdge* e = net->getEdge(stop.edge);
            it = std::find(it, edges.end(), e);
            if (it == edges.end()) {
                mh->informf(TL("Stop edge '%' is inconsistent with via edges for vehicle '%'."), e->getID(), veh.getID());
                return false;
            }
        }
    }
    return true;
}

} // namespace

// ===========================================================================
// method definitions
// ===========================================================================
RORouteDef::RORouteDef(const std::string& id, const int lastUsed,
                       const bool tryRepair, const bool mayBeDisconnected) :
    Named(StringUtils::convertUmlaute(id)),
    myPrecomputed(nullptr), myLastUsed(lastUsed), myTryRepair(tryRepair),
    myMayBeDisconnected(mayBeDisconnected),
    myDiscardSilent(false) {
}


void
RORouteDef::addAlternativeDef(const RORouteDef* alt) {
    std::copy(alt->myAlternatives.begin(), alt->myAlternatives.end(),
              back_inserter(myAlternatives));
}


std::shared_ptr<RORoute>
RORouteDef::buildCurrentRoute(SUMOAbstractRouter<ROEdge, ROVehicle>& router,
                              SUMOTime begin, const ROVehicle& veh) const {
    if (myPrecomputed == nullptr) {
        preComputeCurrentRoute(router, begin, veh);
    }
    return myPrecomputed;
}


void
RORouteDef::validateAlternatives(const ROVehicle* veh, MsgHandler* errorHandler) {
    for (int i = 0; i < (int)myAlternatives.size();) {
        if ((i != myLastUsed || mySkipNewRoutes) && !myAlternatives[i]->isPermitted(veh, errorHandler)) {
            myAlternatives.erase(myAlternatives.begin() + i);
            if (myLastUsed > i) {
                myLastUsed--;
            }
        } else {
            i++;
        }
    }
}


void
RORouteDef::preComputeCurrentRoute(SUMOAbstractRouter<ROEdge, ROVehicle>& router,
                                   SUMOTime begin, const ROVehicle& veh) const {
    myNewRoute = false;
    const OptionsCont& oc = OptionsCont::getOptions();
    const bool ignoreErrors = oc.getBool("ignore-errors");
    const bool hasRestrictions = RONet::getInstance()->hasParamRestrictions();
    assert(myAlternatives[0]->getEdgeVector().size() > 0);
    MsgHandler* mh = ignoreErrors ? MsgHandler::getWarningInstance() : MsgHandler::getErrorInstance();
    if (myAlternatives[0]->getFirst()->prohibits(&veh, hasRestrictions) && (!oc.getBool("repair.from")
            // do not try to reassign starting edge for trip input
            || myMayBeDisconnected || myAlternatives[0]->getEdgeVector().size() < 2)) {
        mh->informf(TL("Vehicle '%' is not allowed to depart on edge '%'."), veh.getID(), myAlternatives[0]->getFirst()->getID());
        return;
    } else if (myAlternatives[0]->getLast()->prohibits(&veh, hasRestrictions) && (!oc.getBool("repair.to")
               // do not try to reassign destination edge for trip input
               || myMayBeDisconnected || myAlternatives[0]->getEdgeVector().size() < 2)) {
        // this check is not strictly necessary unless myTryRepair is set.
        // However, the error message is more helpful than "no connection found"
        mh->informf(TL("Vehicle '%' is not allowed to arrive on edge '%'."), veh.getID(), myAlternatives[0]->getLast()->getID());
        return;
    }
    const bool skipTripRouting = (oc.exists("write-trips") && oc.getBool("write-trips")
                                  && RouteCostCalculator<RORoute, ROEdge, ROVehicle>::getCalculator().skipRouteCalculation());
    if ((myTryRepair && !skipTripRouting) || myUsingJTRR) {
        ConstROEdgeVector newEdges;
        if (repairCurrentRoute(router, begin, veh, myAlternatives[0]->getEdgeVector(), newEdges)) {
            if (myAlternatives[0]->getEdgeVector() != newEdges) {
                if (!myMayBeDisconnected) {
                    WRITE_WARNINGF(TL("Repaired route of vehicle '%'."), veh.getID());
                }
                myNewRoute = true;
                RGBColor* col = myAlternatives[0]->getColor() != nullptr ? new RGBColor(*myAlternatives[0]->getColor()) : nullptr;
                myPrecomputed = std::make_shared<RORoute>(myID, 0, myAlternatives[0]->getProbability(), newEdges, col, myAlternatives[0]->getStops());
            } else {
                myPrecomputed = myAlternatives[0];
            }
        }
        return;
    }
    if (RouteCostCalculator<RORoute, ROEdge, ROVehicle>::getCalculator().skipRouteCalculation()
            || OptionsCont::getOptions().getBool("remove-loops")) {
        if (skipTripRouting || myAlternatives[myLastUsed]->isValid(veh, ignoreErrors)) {
            myPrecomputed = myAlternatives[myLastUsed];
        }
    } else {
        // build a new route to test whether it is better
        ConstROEdgeVector oldEdges({getOrigin(), getDestination()});
        ConstROEdgeVector edges;
        if (repairCurrentRoute(router, begin, veh, oldEdges, edges, true)) {
            if (edges.front()->isTazConnector()) {
                edges.erase(edges.begin());
            }
            if (edges.back()->isTazConnector()) {
                edges.pop_back();
            }
            // check whether the same route was already used
            int existing = -1;
            for (int i = 0; i < (int)myAlternatives.size(); i++) {
                if (edges == myAlternatives[i]->getEdgeVector()) {
                    existing = i;
                    break;
                }
            }
            if (existing >= 0) {
                myPrecomputed = myAlternatives[existing];
            } else {
                RGBColor* col = myAlternatives[0]->getColor() != nullptr ? new RGBColor(*myAlternatives[0]->getColor()) : nullptr;
                myPrecomputed = std::make_shared<RORoute>(myID, 0, 1, edges, col, myAlternatives[0]->getStops());
                myNewRoute = true;
            }
        }
    }
}


bool
RORouteDef::repairCurrentRoute(SUMOAbstractRouter<ROEdge, ROVehicle>& router,
                               SUMOTime begin, const ROVehicle& veh,
                               ConstROEdgeVector oldEdges, ConstROEdgeVector& newEdges,
                               bool isTrip) const {
    MsgHandler* mh = (OptionsCont::getOptions().getBool("ignore-errors") ?
                      MsgHandler::getWarningInstance() : MsgHandler::getErrorInstance());
    RONet* net = RONet::getInstance();
    const int initialSize = (int)oldEdges.size();
    const bool hasRestrictions = RONet::getInstance()->hasParamRestrictions();
    if (net->hasProhibitions() && router.supportsProhibitions()) {
        if (net->getProhibitions().size() > 0 && !router.hasProhibitions()) {
            router.prohibit(net->getProhibitions());
        }
        net->updateLaneProhibitions(begin);
    }
    if (initialSize == 1) {
        if (myUsingJTRR) {
            /// only ROJTRRouter is supposed to handle this type of input
            bool ok = router.compute(oldEdges.front(), nullptr, &veh, begin, newEdges);
            myDiscardSilent = ok && newEdges.size() == 0;
        } else {
            newEdges = oldEdges;
        }
    } else {
        if (oldEdges.front()->prohibits(&veh, hasRestrictions)) {
            // option repair.from is in effect
            const std::string& frontID = oldEdges.front()->getID();
            for (ConstROEdgeVector::iterator i = oldEdges.begin(); i != oldEdges.end();) {
                if ((*i)->prohibits(&veh, hasRestrictions) || (*i)->isInternal()) {
                    i = oldEdges.erase(i);
                } else {
                    WRITE_MESSAGE("Changing invalid starting edge '" + frontID
                                  + "' to '" + (*i)->getID() + "' for vehicle '" + veh.getID() + "'.");
                    break;
                }
            }
        }
        if (oldEdges.size() == 0) {
            mh->informf(TL("Could not find new starting edge for vehicle '%'."), veh.getID());
            return false;
        }
        if (oldEdges.back()->prohibits(&veh, hasRestrictions)) {
            // option repair.to is in effect
            const std::string& backID = oldEdges.back()->getID();
            // oldEdges cannot get empty here, otherwise we would have left the stage when checking "from"
            while (oldEdges.back()->prohibits(&veh, hasRestrictions) || oldEdges.back()->isInternal()) {
                oldEdges.pop_back();
            }
            WRITE_MESSAGE("Changing invalid destination edge '" + backID
                          + "' to edge '" + oldEdges.back()->getID() + "' for vehicle '" + veh.getID() + "'.");
        }
        std::vector<ROVehicle::Mandatory> mandatory = veh.getMandatoryEdges(oldEdges.front(), oldEdges.back());
        assert(mandatory.size() >= 2);
        // removed prohibited
        for (ConstROEdgeVector::iterator i = oldEdges.begin(); i != oldEdges.end();) {
            if ((*i)->prohibits(&veh, hasRestrictions) || (*i)->isInternal()) {
                // no need to check the mandatories here, this was done before
                WRITE_MESSAGEF(TL("Removing invalid edge '%' from route for vehicle '%'."), (*i)->getID(), veh.getID());
                i = oldEdges.erase(i);
            } else {
                ++i;
            }
        }
        // reconnect remaining edges
        if (mandatory.size() > oldEdges.size() && initialSize > 2) {
            WRITE_MESSAGEF(TL("There are stop edges which were not part of the original route for vehicle '%'."), veh.getID());
        }
        const OptionsCont& oc = OptionsCont::getOptions();
        const double anchorDetourFactor = !myMayBeDisconnected && !isTrip
                                          && oc.exists("repair.max-anchor-detour-factor")
                                          ? oc.getFloat("repair.max-anchor-detour-factor") : -1;
        if (anchorDetourFactor >= 0) {
            return repairWithAnchorDetour(router, begin, veh, std::move(oldEdges), mandatory, anchorDetourFactor, newEdges, mh)
                   && checkStopConsistency(veh, newEdges, mh);
        }
        ConstROEdgeVector targets;
        bool checkPositions = false;
        if (mandatory.size() >= oldEdges.size()) {
            for (auto m : mandatory) {
                targets.push_back(m.edge);
                checkPositions |= m.pos >= 0;
            }
        } else {
            targets = oldEdges;
        }
        newEdges.push_back(targets.front());
        auto nextMandatory = mandatory.begin() + 1;
        while (nextMandatory != mandatory.end()
                && targets.front() == nextMandatory->edge
                && (nextMandatory->edge != (nextMandatory - 1)->edge
                    || nextMandatory->pos >= (nextMandatory - 1)->pos
                    // ignore invalid via stop pos
                    || nextMandatory->pos < 0)) {
            nextMandatory++;
        }
        const double maxDetourFactor = oc.getFloat("repair.max-detour-factor");
        const bool backtrackStepwise = oc.getBool("repair.backtrack-stepwise");
        int lastMandatory = 0;
        std::vector<int> backTrackable({0});
        for (ConstROEdgeVector::const_iterator i = targets.begin() + 1;
                i != targets.end() && nextMandatory != mandatory.end(); ++i) {
            const ROEdge* prev = *(i - 1);
            const ROEdge* cur = *i;
            if (prev->isConnectedTo(*cur, veh.getVClass()) && (!isRailway(veh.getVClass()) || prev->getBidiEdge() != cur)) {
                newEdges.push_back(cur);
                backTrackable.push_back((int)newEdges.size() - 1);
            } else {
                if (initialSize > 2) {
                    // only inform if the input is (probably) not a trip
                    WRITE_MESSAGEF(TL("Edge '%' not connected to edge '%' for vehicle '%'."), (*(i - 1))->getID(), (*i)->getID(), veh.getID());
                }
                const ROEdge* last = newEdges.back();
                newEdges.pop_back();
                if (last->isTazConnector() && newEdges.size() > 1) {
                    // assume this was a viaTaz
                    last = newEdges.back();
                    newEdges.pop_back();
                    if (backTrackable.size() > 1) {
                        backTrackable.pop_back();
                    }
                }
                if (veh.hasJumps() && (nextMandatory - 1)->isJump) {
                    while (*i != nextMandatory->edge) {
                        ++i;
                    }
                    newEdges.push_back(last);
                    newEdges.push_back(*i);
                    //std::cout << " skipJump mIndex=" << (nextMandatory - 1 - mandatory.begin()) << " last=" << last->getID() << " next=" << (*i)->getID() << " newEdges=" << toString(newEdges) << "\n";
                } else {
                    int numEdgesBefore = (int)newEdges.size();
                    ConstROEdgeVector::const_iterator iMandatory = targets.end();
                    if (backtrackStepwise) {
                        iMandatory = std::find(i, targets.cend(), nextMandatory->edge);
                        if (iMandatory == targets.end()) {
                            iMandatory = targets.end() - 1;
                        }
                    }
                    const bool canBacktrack = backtrackStepwise
                                              ? (backTrackable.size() > 1 || i != iMandatory)
                                              : (lastMandatory < (int)newEdges.size() && last != newEdges[lastMandatory]);
                    if (myTryRepair && canBacktrack) {
                        router.setMsgHandler(MsgHandler::getWarningInstance());
                    }
                    bool ok;
                    if (checkPositions
                            && mandatory[i - targets.begin() - 1].pos >= 0
                            && mandatory[i - targets.begin()].pos >= 0) {
                        ok = router.compute(
                                 last, mandatory[i - targets.begin() - 1].pos,
                                 *i, mandatory[i - targets.begin()].pos,
                                 &veh, begin, newEdges);
                    } else {
                        ok = router.compute(last, *i, &veh, begin, newEdges);
                    }
                    router.setMsgHandler(mh);
                    const bool checkDetour = !myMayBeDisconnected && !isTrip;
                    bool needBacktrack = !ok;
                    if (ok && checkDetour && last != (*i)) {
                        double airDist = last->getToJunction()->getPosition().distanceTo(
                                             (*i)->getFromJunction()->getPosition());
                        double repairDist = 0;
                        for (auto it2 = (newEdges.begin() + numEdgesBefore + 1); it2 != newEdges.end() && it2 != newEdges.end() - 1; it2++) {
                            repairDist += (*it2)->getLength();
                        }
                        const double detourFactor = repairDist / MAX2(airDist, 1.0);
                        const double detour = MAX2(0.0, repairDist - airDist);
                        if (detourFactor > maxDetourFactor) {
                            WRITE_MESSAGEF("    Backtracking to avoid detour of %m for gap of %m)", detour, airDist);
                            needBacktrack = true;
                        } else if (detourFactor > 1.1) {
                            WRITE_MESSAGEF("    Taking detour of %m to avoid gap of %m)", detour, airDist);
                        }
                    }
                    if (needBacktrack) {
                        if (backtrackStepwise) {
                            if (canBacktrack) {
                                newEdges.resize(numEdgesBefore);
                                newEdges.push_back(last);
                                const ROEdge* failedTarget = *i;
                                if (!backTrackStepwise(router, i, iMandatory, backTrackable, newEdges, veh, begin, checkDetour, maxDetourFactor)) {
                                    mh->informf(TL("Mandatory edge '%' not reachable by vehicle '%'."), failedTarget->getID(), veh.getID());
                                    return false;
                                }
                            } else if (!ok) {
                                mh->informf(TL("Mandatory edge '%' not reachable by vehicle '%'."), (*i)->getID(), veh.getID());
                                return false;
                            } else if ((int)newEdges.size() - 1 != backTrackable.back()) {
                                backTrackable.push_back((int)newEdges.size() - 1);
                            }
                        } else if (!ok) {
                            if (lastMandatory >= (int)newEdges.size() || last == newEdges[lastMandatory] || !backTrack(router, i, lastMandatory, nextMandatory->edge, newEdges, veh, begin)) {
                                mh->informf(TL("Mandatory edge '%' not reachable by vehicle '%'."), (*i)->getID(), veh.getID());
                                return false;
                            }
                        } else {
                            backTrack(router, i, lastMandatory, nextMandatory->edge, newEdges, veh, begin);
                        }
                    } else if ((int)newEdges.size() - 1 != backTrackable.back()) {
                        backTrackable.push_back((int)newEdges.size() - 1);
                    }
                }
            }
            while (nextMandatory != mandatory.end()
                    && *i == nextMandatory->edge
                    && (nextMandatory->edge != (nextMandatory - 1)->edge
                        || nextMandatory->pos >= (nextMandatory - 1)->pos
                        // ignore invalid via stop pos
                        || nextMandatory->pos < 0)) {
                nextMandatory++;
                lastMandatory = (int)newEdges.size() - 1;
                backTrackable = {lastMandatory};
            }
        }
        return checkStopConsistency(veh, newEdges, mh);
    }
    return true;
}


bool
RORouteDef::backTrack(SUMOAbstractRouter<ROEdge, ROVehicle>& router,
                      ConstROEdgeVector::const_iterator& i, int lastMandatory, const ROEdge* nextMandatory,
                      ConstROEdgeVector& newEdges, const ROVehicle& veh, SUMOTime begin) {
    ConstROEdgeVector edges;
    bool ok = router.compute(newEdges[lastMandatory], nextMandatory, &veh, begin, edges, true);
    if (!ok) {
        return false;
    }

    while (*i != nextMandatory) {
        ++i;
    }
    newEdges.erase(newEdges.begin() + lastMandatory + 1, newEdges.end());
    std::copy(edges.begin() + 1, edges.end(), back_inserter(newEdges));
    return true;
}


bool
RORouteDef::backTrackStepwise(SUMOAbstractRouter<ROEdge, ROVehicle>& router,
                              ConstROEdgeVector::const_iterator& i,
                              ConstROEdgeVector::const_iterator iMandatory,
                              std::vector<int>& backTrackable,
                              ConstROEdgeVector& newEdges,
                              const ROVehicle& veh, SUMOTime begin,
                              bool checkDetour, double maxDetourFactor) {
    int leftIdx = (int)backTrackable.size() - 1;
    ConstROEdgeVector::const_iterator rightIt = i;
    while (leftIdx > 0 || rightIt != iMandatory) {
        if (leftIdx > 0) {
            --leftIdx;
        }
        if (rightIt != iMandatory) {
            ++rightIt;
        }
        const ROEdge* fromEdge = newEdges[backTrackable[leftIdx]];
        const ROEdge* toEdge = *rightIt;
        ConstROEdgeVector edges;
        if (!router.compute(fromEdge, toEdge, &veh, begin, edges, true)) {
            continue;
        }
        if (checkDetour && (leftIdx > 0 || rightIt != iMandatory) && fromEdge != toEdge) {
            const double airDist = fromEdge->getToJunction()->getPosition().distanceTo(
                                       toEdge->getFromJunction()->getPosition());
            double repairDist = 0;
            for (ConstROEdgeVector::const_iterator it2 = edges.begin() + 1; it2 != edges.end() && it2 != edges.end() - 1; ++it2) {
                repairDist += (*it2)->getLength();
            }
            if (repairDist / MAX2(airDist, 1.0) > maxDetourFactor) {
                continue;
            }
        }
        i = rightIt;
        newEdges.erase(newEdges.begin() + backTrackable[leftIdx] + 1, newEdges.end());
        std::copy(edges.begin() + 1, edges.end(), std::back_inserter(newEdges));
        backTrackable.resize(leftIdx + 1);
        if ((int)newEdges.size() - 1 != backTrackable.back()) {
            backTrackable.push_back((int)newEdges.size() - 1);
        }
        return true;
    }
    return false;
}


std::shared_ptr<RORoute>
RORouteDef::addAlternative(SUMOAbstractRouter<ROEdge, ROVehicle>& router,
                           const ROVehicle* const veh, std::shared_ptr<RORoute> current, SUMOTime begin,
                           MsgHandler* errorHandler) {
    std::shared_ptr<RORoute> replaced = nullptr;
    if (myTryRepair || myUsingJTRR) {
        if (myNewRoute) {
            replaced = myAlternatives[0];
            myAlternatives[0] = current;
        }
        if (!router.isValid(current->getEdgeVector(), veh, STEPS2TIME(begin))) {
            throw ProcessError("Route '" + getID() + "' (vehicle '" + veh->getID() + "') is not valid.");
        }
        double costs = router.recomputeCosts(current->getEdgeVector(), veh, begin);
        if (veh->hasJumps()) {
            // @todo: jumpTime should be applied in recomputeCost to ensure the
            // correctness of time-dependent traveltimes
            costs += STEPS2TIME(veh->getJumpTime());
        }
        current->setCosts(costs);
        return replaced;
    }
    // add the route when it's new
    if (myAlternatives.back()->getProbability() < 0 || !myAlternatives.back()->isPermitted(veh, errorHandler)) {
        if (myAlternatives.back()->getProbability() >= 0 && errorHandler == MsgHandler::getErrorInstance()) {
            throw ProcessError("Route '" + current->getID() + "' (vehicle '" + veh->getID() + "') is not valid.");
        }
        myAlternatives.pop_back();
    }
    if (myNewRoute) {
        myAlternatives.push_back(current);
    }
    // recompute the costs and (when a new route was added) scale the probabilities
    const double scale = double(myAlternatives.size() - 1) / double(myAlternatives.size());
    for (const std::shared_ptr<RORoute>& alt : myAlternatives) {
        if (!router.isValid(alt->getEdgeVector(), veh, STEPS2TIME(begin))) {
            throw ProcessError("Route '" + current->getID() + "' (vehicle '" + veh->getID() + "') is not valid.");
        }
        // recompute the costs for all routes
        const double newCosts = router.recomputeCosts(alt->getEdgeVector(), veh, begin);
        assert(myAlternatives.size() != 0);
        if (myNewRoute) {
            if (alt == current) {
                // set initial probability and costs
                alt->setProbability(1. / (double) myAlternatives.size());
                alt->setCosts(newCosts);
            } else {
                // rescale probs for all others
                alt->setProbability(alt->getProbability() * scale);
            }
        }
        RouteCostCalculator<RORoute, ROEdge, ROVehicle>::getCalculator().setCosts(alt, newCosts, alt == myAlternatives[myLastUsed]);
    }
    assert(myAlternatives.size() != 0);
    RouteCostCalculator<RORoute, ROEdge, ROVehicle>::getCalculator().calculateProbabilities(myAlternatives, veh, veh->getDepartureTime());
    const bool keepRoute = RouteCostCalculator<RORoute, ROEdge, ROVehicle>::getCalculator().keepRoute();
    if (!RouteCostCalculator<RORoute, ROEdge, ROVehicle>::getCalculator().keepAllRoutes() && !keepRoute) {
        // remove with probability of 0 (not mentioned in Gawron)
        for (std::vector<std::shared_ptr<RORoute>>::iterator i = myAlternatives.begin(); i != myAlternatives.end();) {
            if ((*i)->getProbability() == 0) {
                i = myAlternatives.erase(i);
            } else {
                i++;
            }
        }
    }
    int maxNumber = RouteCostCalculator<RORoute, ROEdge, ROVehicle>::getCalculator().getMaxRouteNumber();
    if ((int)myAlternatives.size() > maxNumber) {
        std::shared_ptr<const RORoute> last = myAlternatives[myLastUsed];
        // only keep the routes with highest probability
        sort(myAlternatives.begin(), myAlternatives.end(), [](const std::shared_ptr<const RORoute> a, const std::shared_ptr<const RORoute> b) {
            return a->getProbability() > b->getProbability();
        });
        if (keepRoute) {
            for (int i = 0; i < (int)myAlternatives.size(); i++) {
                if (myAlternatives[i] == last) {
                    myLastUsed = i;
                    break;
                }
            }
            if (myLastUsed >= maxNumber) {
                std::swap(myAlternatives[maxNumber - 1], myAlternatives[myLastUsed]);
                myLastUsed = maxNumber - 1;
            }
        }
        myAlternatives.erase(myAlternatives.begin() + maxNumber, myAlternatives.end());
    }
    // rescale probabilities
    double newSum = 0.;
    for (const std::shared_ptr<RORoute>& alt : myAlternatives) {
        newSum += alt->getProbability();
    }
    assert(newSum > 0);
    // @note newSum may be larger than 1 for numerical reasons
    for (const std::shared_ptr<RORoute>& alt : myAlternatives) {
        alt->setProbability(alt->getProbability() / newSum);
    }

    // find the route to use
    if (!keepRoute) {
        double chosen = RandHelper::rand();
        myLastUsed = 0;
        for (const std::shared_ptr<RORoute>& alt : myAlternatives) {
            chosen -= alt->getProbability();
            if (chosen <= 0) {
                return nullptr;
            }
            myLastUsed++;
        }
    }
    return nullptr;
}


const ROEdge*
RORouteDef::getOrigin() const {
    return myAlternatives.back()->getFirst();
}


const ROEdge*
RORouteDef::getDestination() const {
    return myAlternatives.back()->getLast();
}


OutputDevice&
RORouteDef::writeXMLDefinition(OutputDevice& dev, const ROVehicle* const veh,
                               bool asAlternatives, bool withExitTimes, bool withCost, bool withLength) const {
    if (asAlternatives) {
        dev.openTag(SUMO_TAG_ROUTE_DISTRIBUTION).writeAttr(SUMO_ATTR_LAST, myLastUsed);
        for (int i = 0; i != (int)myAlternatives.size(); i++) {
            myAlternatives[i]->writeXMLDefinition(dev, veh, true, true, withExitTimes, withLength);
        }
        dev.closeTag();
        return dev;
    } else {
        return myAlternatives[myLastUsed]->writeXMLDefinition(dev, veh, withCost, false, withExitTimes, withLength);
    }
}


RORouteDef*
RORouteDef::copy(const std::string& id, const SUMOTime stopOffset) const {
    RORouteDef* result = new RORouteDef(id, 0, myTryRepair, myMayBeDisconnected);
    for (const std::shared_ptr<const RORoute> route : myAlternatives) {
        RGBColor* col = route->getColor() != nullptr ? new RGBColor(*route->getColor()) : nullptr;
        std::shared_ptr<RORoute> newRoute = std::make_shared<RORoute>(id, route->getCosts(), route->getProbability(), route->getEdgeVector(), col, route->getStops());
        newRoute->addStopOffset(stopOffset);
        result->addLoadedAlternative(newRoute);
    }
    return result;
}


double
RORouteDef::getOverallProb() const {
    double sum = 0.;
    for (const std::shared_ptr<const RORoute> r : myAlternatives) {
        sum += r->getProbability();
    }
    return sum;
}


/****************************************************************************/
