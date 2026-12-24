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
        ConstROEdgeVector targets;
        bool checkPositions = false;
        const bool useMandatory = mandatory.size() >= oldEdges.size();
        if (useMandatory) {
            for (const auto& m : mandatory) {
                targets.push_back(m.edge);
                checkPositions |= m.pos >= 0;
            }
        } else {
            targets = oldEdges;
        }
        newEdges.push_back(targets.front());
        SUMOTime currentTime = begin;
        double curPos = MAX2(0.0, mandatory.front().pos);
        mandatory.front().advanceStopTime(targets.front(), veh, router, curPos, currentTime);
        auto nextMandatory = mandatory.begin() + 1;
        while (nextMandatory != mandatory.end()
                && targets.front() == nextMandatory->edge
                && (nextMandatory->edge != (nextMandatory - 1)->edge
                    || nextMandatory->pos >= (nextMandatory - 1)->pos
                    // ignore invalid via stop pos
                    || nextMandatory->pos < 0)) {
            if (!useMandatory) {
                if (nextMandatory->pos > curPos) {
                    double segTT = 0.;
                    router.recomputeCostsPos({targets.front()}, &veh, curPos, nextMandatory->pos, currentTime, nullptr, &segTT);
                    currentTime += TIME2STEPS(segTT);
                    curPos = nextMandatory->pos;
                }
                nextMandatory->advanceStopTime(targets.front(), veh, router, curPos, currentTime);
            }
            nextMandatory++;
        }
        const OptionsCont& oc = OptionsCont::getOptions();
        const double maxDetourFactor = oc.getFloat("repair.max-detour-factor");
        const bool backtrackStepwise = oc.getBool("repair.backtrack-stepwise");
        std::vector<RepairCheckpoint> backTrackable{{0, currentTime, curPos}};
        RepairCheckpoint beforeConnector{-1, begin, 0.};
        const auto arrivalTime = [&](const RepairCheckpoint& from, int endIndex, double endPos) {
            ConstROEdgeVector segment(newEdges.begin() + from.edgeIndex, newEdges.begin() + endIndex + 1);
            // Reaching a virtual sink means traversing its entire real predecessor.
            if (segment.back()->isTazConnector() && segment.size() > 1) {
                endPos = segment[segment.size() - 2]->getLength();
            }
            double travelTime = 0.;
            router.recomputeCostsPos(segment, &veh, from.pos, endPos, from.time, nullptr, &travelTime);
            return from.time + TIME2STEPS(travelTime);
        };
        for (ConstROEdgeVector::const_iterator i = targets.begin() + 1;
                i != targets.end() && nextMandatory != mandatory.end(); ++i) {
            const ROEdge* prev = *(i - 1);
            const ROEdge* cur = *i;
            const int mIdx = (int)(i - targets.begin());
            RepairCheckpoint origin = backTrackable.back();
            bool jumped = false;
            if (prev->isConnectedTo(*cur, veh.getVClass()) && (!isRailway(veh.getVClass()) || prev->getBidiEdge() != cur)) {
                newEdges.push_back(cur);
            } else {
                if (initialSize > 2) {
                    // only inform if the input is (probably) not a trip
                    WRITE_MESSAGEF(TL("Edge '%' not connected to edge '%' for vehicle '%'."), prev->getID(), cur->getID(), veh.getID());
                }
                const ROEdge* last = newEdges.back();
                newEdges.pop_back();
                if (last->isTazConnector() && newEdges.size() > 1) {
                    // A via junction uses a virtual sink. Start the next query on the real predecessor,
                    // using its checkpoint before traversing the edge to reach the sink.
                    last = newEdges.back();
                    newEdges.pop_back();
                    assert(beforeConnector.edgeIndex == (int)newEdges.size());
                    origin = beforeConnector;
                    backTrackable.pop_back();
                    if (!backTrackable.empty() && backTrackable.back().edgeIndex == origin.edgeIndex) {
                        backTrackable.back() = origin;
                    } else {
                        backTrackable.push_back(origin);
                    }
                }
                if (veh.hasJumps() && (nextMandatory - 1)->isJump) {
                    const ROVehicle::Mandatory& jumpM = *(nextMandatory - 1);
                    i = std::find(i, targets.cend(), nextMandatory->edge);
                    if (i == targets.end()) {
                        mh->informf(TL("Mandatory edge '%' not reachable by vehicle '%'."), nextMandatory->edge->getID(), veh.getID());
                        return false;
                    }
                    newEdges.push_back(last);
                    newEdges.push_back(*i);
                    currentTime = MAX2(origin.time + MAX2((SUMOTime)0, jumpM.jump), jumpM.jumpUntil);
                    curPos = 0.;
                    jumped = true;
                } else {
                    const int numEdgesBefore = (int)newEdges.size();
                    auto iMandatory = targets.cend();
                    if (backtrackStepwise) {
                        iMandatory = std::find(i, targets.cend(), nextMandatory->edge);
                        if (iMandatory == targets.cend()) {
                            iMandatory = targets.cend() - 1;
                        }
                    }
                    const RepairCheckpoint mandatoryOrigin = backTrackable.front();
                    const bool canBacktrack = backtrackStepwise
                                              ? (backTrackable.size() > 1 || i != iMandatory)
                                              : (mandatoryOrigin.edgeIndex < numEdgesBefore
                                                 && last != newEdges[mandatoryOrigin.edgeIndex]);
                    if (myTryRepair && canBacktrack) {
                        router.setMsgHandler(MsgHandler::getWarningInstance());
                    }
                    bool ok;
                    if (checkPositions && mandatory[mIdx - 1].pos >= 0 && mandatory[mIdx].pos >= 0) {
                        ok = router.compute(last, origin.pos, *i, mandatory[mIdx].pos, &veh, origin.time, newEdges);
                    } else {
                        ok = router.compute(last, *i, &veh, origin.time, newEdges);
                    }
                    router.setMsgHandler(mh);
                    const bool checkDetour = !myMayBeDisconnected && !isTrip;
                    bool needBacktrack = !ok;
                    if (ok && checkDetour && last != *i) {
                        double airDist = last->getToJunction()->getPosition().distanceTo(
                                             (*i)->getFromJunction()->getPosition());
                        double repairDist = 0;
                        for (auto it2 = newEdges.begin() + numEdgesBefore + 1; it2 != newEdges.end() && it2 != newEdges.end() - 1; ++it2) {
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
                        if (backtrackStepwise && canBacktrack) {
                            newEdges.resize(numEdgesBefore);
                            newEdges.push_back(last);
                            const ROEdge* failedTarget = *i;
                            ok = backTrackStepwise(router, i, iMandatory, backTrackable, newEdges, veh, origin, checkDetour, maxDetourFactor);
                            if (!ok) {
                                mh->informf(TL("Mandatory edge '%' not reachable by vehicle '%'."), failedTarget->getID(), veh.getID());
                                return false;
                            }
                        } else if (!backtrackStepwise && (canBacktrack || ok)
                                   && std::find(i, targets.cend(), nextMandatory->edge) != targets.cend()
                                   && backTrack(router, i, mandatoryOrigin.edgeIndex, nextMandatory->edge, newEdges, veh, mandatoryOrigin.time)) {
                            origin = mandatoryOrigin;
                            backTrackable.resize(1);
                        } else if (!ok) {
                            mh->informf(TL("Mandatory edge '%' not reachable by vehicle '%'."), (*i)->getID(), veh.getID());
                            return false;
                        }
                    }
                }
            }
            assert(!newEdges.empty());
            const int edgeIndex = (int)newEdges.size() - 1;
            const int destination = (int)(i - targets.begin());
            const double targetPos = (useMandatory && mandatory[destination].pos >= 0) ? mandatory[destination].pos : 0.;
            if (!jumped) {
                curPos = edgeIndex == origin.edgeIndex ? MAX2(origin.pos, targetPos) : targetPos;
                currentTime = arrivalTime(origin, edgeIndex, curPos);
            }
            if (useMandatory) {
                mandatory[destination].advanceStopTime(*i, veh, router, curPos, currentTime);
            }
            bool reachedMandatory = false;
            while (nextMandatory != mandatory.end()
                    && *i == nextMandatory->edge
                    && (nextMandatory->edge != (nextMandatory - 1)->edge
                        || nextMandatory->pos >= (nextMandatory - 1)->pos
                        // ignore invalid via stop pos
                        || nextMandatory->pos < 0)) {
                if (!useMandatory) {
                    nextMandatory->advanceStopTime(*i, veh, router, curPos, currentTime);
                }
                nextMandatory++;
                reachedMandatory = true;
            }
            if ((*i)->isTazConnector() && edgeIndex > origin.edgeIndex) {
                const int predecessor = edgeIndex - 1;
                beforeConnector = predecessor == origin.edgeIndex
                                  ? origin : RepairCheckpoint{predecessor, arrivalTime(origin, predecessor, 0.), 0.};
            }
            const RepairCheckpoint reached{edgeIndex, currentTime, curPos};
            if (reachedMandatory) {
                backTrackable.clear();
            }
            if (!backTrackable.empty() && backTrackable.back().edgeIndex == edgeIndex) {
                backTrackable.back() = reached;
            } else {
                backTrackable.push_back(reached);
            }
        }
        if (veh.getParameter().via.size() > 0 && veh.getParameter().stops.size() > 0) {
            // check consistency of stops and vias
            auto it = newEdges.begin();
            for (const auto& stop : veh.getParameter().stops) {
                const ROEdge* e = net->getEdge(stop.edge);
                it = std::find(it, newEdges.end(), e);
                if (it == newEdges.end()) {
                    mh->informf(TL("Stop edge '%' is inconsistent with via edges for vehicle '%'."), e->getID(), veh.getID());
                    return false;
                }
            }
        }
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
                              std::vector<RepairCheckpoint>& backTrackable,
                              ConstROEdgeVector& newEdges,
                              const ROVehicle& veh, RepairCheckpoint& acceptedOrigin,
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
        const RepairCheckpoint& origin = backTrackable[leftIdx];
        const ROEdge* fromEdge = newEdges[origin.edgeIndex];
        const ROEdge* toEdge = *rightIt;
        ConstROEdgeVector edges;
        if (!router.compute(fromEdge, toEdge, &veh, origin.time, edges, true)) {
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
        acceptedOrigin = origin;
        newEdges.erase(newEdges.begin() + origin.edgeIndex + 1, newEdges.end());
        std::copy(edges.begin() + 1, edges.end(), std::back_inserter(newEdges));
        backTrackable.resize(leftIdx + 1);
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
