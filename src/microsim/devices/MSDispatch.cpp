/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2007-2026 German Aerospace Center (DLR) and others.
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
/// @file    MSDispatch.cpp
/// @author  Jakob Erdmann
/// @date    16.12.2019
///
// An algorithm that performs dispatch for the taxi device
/****************************************************************************/
#include <config.h>

#include <cassert>
#include <functional>
#include <limits>
#include <utils/xml/SUMOSAXAttributes.h>
#include <microsim/MSNet.h>
#include <utils/options/OptionsCont.h>
#include <microsim/MSEdge.h>
#include <microsim/MSGlobals.h>
#include <microsim/transportables/MSTransportable.h>
#include "MSRoutingEngine.h"
#include "MSDispatch.h"

//#define DEBUG_RESERVATION
//#define DEBUG_DETOUR
//#define DEBUG_COND2(obj) (obj->getID() == "p0")
#define DEBUG_COND2(obj) (true)


// ===========================================================================
// Reservation methods
// ===========================================================================

// ===========================================================================
// MSDispatch::PendingReservations methods
// ===========================================================================
bool
MSDispatch::PendingReservations::RouteLess::operator()(const Route& a, const Route& b) const {
    const std::less<const MSEdge*> less;
    return a.first == b.first ? less(a.second, b.second) : less(a.first, b.first);
}


const std::vector<Reservation*>*
MSDispatch::PendingReservations::findRoute(const MSEdge* from, const MSEdge* to) const {
    if (!myRouteIndex) {
        return &myReservations;
    }
    const auto it = myRouteIndex->find({from, to});
    return it == myRouteIndex->end() ? nullptr : &it->second;
}


void
MSDispatch::PendingReservations::add(Reservation* res) {
    // Keep the linear scan for small groups to avoid an extra allocation.
    constexpr size_t INDEX_THRESHOLD = 16;
    if (!myRouteIndex && myReservations.size() == INDEX_THRESHOLD) {
        auto index = std::make_unique<RouteIndex>();
        for (Reservation* queued : myReservations) {
            (*index)[{queued->from, queued->to}].push_back(queued);
        }
        myRouteIndex = std::move(index);
    }
    myReservations.push_back(res);
    if (myRouteIndex) {
        try {
            (*myRouteIndex)[{res->from, res->to}].push_back(res);
        } catch (...) {
            myReservations.pop_back();
            throw;
        }
    }
}


void
MSDispatch::PendingReservations::erase(std::vector<Reservation*>::const_iterator pos) {
    if (myRouteIndex) {
        const Reservation* res = *pos;
        auto it = myRouteIndex->find({res->from, res->to});
        assert(it != myRouteIndex->end());
        auto& routeReservations = it->second;
        const auto routePos = std::find(routeReservations.begin(), routeReservations.end(), res);
        assert(routePos != routeReservations.end());
        routeReservations.erase(routePos);
        if (routeReservations.empty()) {
            myRouteIndex->erase(it);
        }
    }
    myReservations.erase(pos);
}


// ===========================================================================
// MSDispatch methods
// ===========================================================================

MSDispatch::MSDispatch(const Parameterised::Map& params) :
    Parameterised(params),
    myOutput(nullptr),
    myReservationCount(0),
    myRoutingMode(StringUtils::toInt(getParameter("routingMode", "1"))) {
    const std::string opt = "device.taxi.dispatch-algorithm.output";
    if (OptionsCont::getOptions().isSet(opt)) {
        OptionsCont::createDeviceByOption(opt, "DispatchInfo");
        myOutput = &OptionsCont::getDeviceByOption(opt);
    }
    myKeepUnreachableResTime = string2time(OptionsCont::getOptions().getString("device.taxi.dispatch-keep-unreachable"));
}

MSDispatch::~MSDispatch() {
    for (const auto& item : myGroupReservations) {
        for (Reservation* res : item.second.all()) {
            delete res;
        }
    }
    myGroupReservations.clear();
}


Reservation*
MSDispatch::addReservation(MSTransportable* person,
                           SUMOTime reservationTime,
                           SUMOTime pickupTime,
                           SUMOTime earliestPickupTime,
                           const MSEdge* from, double fromPos,
                           const MSStoppingPlace* fromStop,
                           const MSEdge* to, double toPos,
                           const MSStoppingPlace* toStop,
                           std::string group,
                           const std::string& line,
                           int maxCapacity,
                           int maxContainerCapacity) {
    std::string resID;
    if (myLoadedReservations.size() > 0) {
        auto itL = myLoadedReservations.find(person->getID());
        if (itL != myLoadedReservations.end()) {
            resID = itL->second;
            myLoadedReservations.erase(itL);
        }
    }
    // no new reservation nedded if the person can be added to an existing group
    if (group == "") {
        // the default empty group implies, no grouping is wanted (and
        // transportable ids are unique)
        group = person->getID();
    } else {
        auto it2 = myRunningReservations.find(group);
        if (it2 != myRunningReservations.end()) {
            for (auto item : it2->second) {
                Reservation* res = const_cast<Reservation*>(item.first);
                if (res->from == from
                        && res->to == to
                        && (res->fromPos == fromPos || res->fromStop == fromStop)
                        && (res->toPos == toPos || res->toStop == toStop)) {
                    MSDevice_Taxi* taxi = item.second;
                    if ((taxi->getState() == taxi->PICKUP
                            && remainingCapacity(taxi, res) > 0
                            && taxi->compatibleLine(taxi->getHolder().getParameter().line, line))
                            || resID == res->id) {
                        //std::cout << SIMTIME << " addPerson=" << person->getID() << " extendRes=" << toString(res->persons) << " taxi=" << taxi->getHolder().getID() << " state=" << taxi->getState() << "\n";
                        res->persons.insert(person);
                        taxi->addCustomer(person, res);
#ifdef DEBUG_RESERVATION
                        if (DEBUG_COND2(person)) std::cout << SIMTIME << " extendedReservation p=" << person->getID() << " resID=" << res->getID() << " taxi=" << taxi->getID() << "\n";
#endif
                        return res;
                    }
                }
            }
        }
    }
    Reservation* result = nullptr;
    PendingReservations& pending = myGroupReservations[group];
    const auto* candidates = pending.findRoute(from, to);
    if (candidates != nullptr) {
        // try to add to existing reservation
        for (Reservation* res : *candidates) {
            if (res->from == from
                    && res->to == to
                    && res->persons.count(person) == 0
                    && (res->fromPos == fromPos || res->fromStop == fromStop)
                    && (res->toPos == toPos || res->toStop == toStop)
                    && (resID.empty() || res->id == resID)) {
                if (res->persons.size() > 0 && (*res->persons.begin())->isPerson() != person->isPerson()) {
                    WRITE_WARNINGF(TL("Mixing reservations of persons and containers with the same group is not supported for % and %"),
                                   (*res->persons.begin())->getID(), person->getID());
                }
                if ((person->isPerson() && (int)res->persons.size() >= maxCapacity) ||
                        (!person->isPerson() && (int)res->persons.size() >= maxContainerCapacity)) {
                    // split group to ensure that at least one taxi is capable of delivering group size.
                    continue;
                }
                res->persons.insert(person);
                result = res;
                break;
            }
        }
    }
    const bool added = result != nullptr;
    if (!added) {
        if (resID.empty()) {
            resID = toString(myReservationCount++);
        }
        auto newRes = std::make_unique<Reservation>(resID, std::vector<const MSTransportable*>{person},
                      reservationTime, pickupTime, earliestPickupTime, from, fromPos, fromStop, to, toPos, toStop, group, line);
        pending.add(newRes.get());
        result = newRes.release();
    }
    myHasServableReservations = true;
#ifdef DEBUG_RESERVATION
    if (DEBUG_COND2(person)) std::cout << SIMTIME
                                           << " addReservation p=" << person->getID()
                                           << " addID=" << result->getID()
                                           << " rT=" << time2string(reservationTime)
                                           << " pT=" << time2string(pickupTime)
                                           << " from=" << from->getID() << " fromPos=" << fromPos
                                           << " to=" << to->getID() << " toPos=" << toPos
                                           << " group=" << group
                                           << " added=" << added
                                           << "\n";
#endif
    return result;
}


std::string
MSDispatch::removeReservation(MSTransportable* person,
                              const MSEdge* from, double fromPos,
                              const MSEdge* to, double toPos,
                              std::string group) {
    if (group == "") {
        // the default empty group implies, no grouping is wanted (and
        // transportable ids are unique)
        group = person->getID();
    }
    std::string removedID = "";
    auto it = myGroupReservations.find(group);
    if (it != myGroupReservations.end()) {
        const auto& reservations = it->second.all();
        for (auto itRes = reservations.begin(); itRes != reservations.end(); ++itRes) {
            Reservation* res = *itRes;
            if (res->persons.count(person) != 0
                    && res->from == from
                    && res->to == to
                    && res->fromPos == fromPos
                    && res->toPos == toPos) {
                res->persons.erase(person);
                if (res->persons.empty()) {
                    removedID = res->id;
                    it->second.erase(itRes);
                    // cleans up MSDispatch_Greedy
                    fulfilledReservation(res);
                    if (reservations.empty()) {
                        myGroupReservations.erase(it);
                    }
                }
                break;
            }
        }
    } else {
        auto it2 = myRunningReservations.find(group);
        if (it2 != myRunningReservations.end()) {
            for (auto item : it2->second) {
                const Reservation* const res = item.first;
                if (res->persons.count(person) != 0
                        && res->from == from
                        && res->to == to
                        && res->fromPos == fromPos
                        && res->toPos == toPos) {
                    if (res->persons.size() == 1) {
                        removedID = res->id;
                    }
                    item.second->cancelCustomer(person);  // will delete res via fulfilledReservation if necessary
                    break;
                }
            }
        }
    }
    myHasServableReservations = myGroupReservations.size() > 0;
#ifdef DEBUG_RESERVATION
    if (DEBUG_COND2(person)) std::cout << SIMTIME
                                           << " removeReservation p=" << person->getID()
                                           << " from=" << from->getID() << " fromPos=" << fromPos
                                           << " to=" << to->getID() << " toPos=" << toPos
                                           << " group=" << group
                                           << " removedID=" << removedID
                                           << " hasServable=" << myHasServableReservations
                                           << "\n";
#endif
    return removedID;
}


Reservation*
MSDispatch::updateReservationFromPos(MSTransportable* person,
                                     const MSEdge* from, double fromPos,
                                     const MSEdge* to, double toPos,
                                     std::string group, double newFromPos) {
    if (group == "") {
        // the default empty group implies, no grouping is wanted (and
        // transportable ids are unique)
        group = person->getID();
    }
    Reservation* result = nullptr;
    std::string updatedID = "";
    auto it = myGroupReservations.find(group);
    if (it != myGroupReservations.end()) {
        for (Reservation* res : it->second.all()) {
            // TODO: if there is already a reservation with the newFromPos, add to this reservation
            // TODO: if there are other persons in this reservation, create a new reservation for the updated one
            if (res->persons.count(person) != 0
                    && res->from == from
                    && res->to == to
                    && res->fromPos == fromPos
                    && res->toPos == toPos) {
                // update fromPos
                res->fromPos = newFromPos;
                result = res;
                updatedID = res->id;
                break;
            }
        }
    }
#ifdef DEBUG_RESERVATION
    if (DEBUG_COND2(person)) std::cout << SIMTIME
                                           << " updateReservationFromPos p=" << person->getID()
                                           << " from=" << from->getID() << " fromPos=" << fromPos
                                           << " to=" << to->getID() << " toPos=" << toPos
                                           << " group=" << group
                                           << " newFromPos=" << newFromPos
                                           << " updatedID=" << updatedID
                                           << "\n";
#endif
    return result;
}


std::vector<Reservation*>
MSDispatch::getReservations() {
    std::vector<Reservation*> reservations;
    for (const auto& it : myGroupReservations) {
        const auto& group = it.second.all();
        reservations.insert(reservations.end(), group.begin(), group.end());
    }
    return reservations;
}


std::vector<const Reservation*>
MSDispatch::getRunningReservations() {
    std::vector<const Reservation*> result;
    for (auto item : myRunningReservations) {
        for (auto item2 : item.second) {
            result.push_back(item2.first);
        }
    }
    return result;
}


void
MSDispatch::servedReservation(const Reservation* res, MSDevice_Taxi* taxi) {
    auto itR = myRunningReservations.find(res->group);
    if (itR != myRunningReservations.end() && itR->second.count(res) != 0) {
#ifdef DEBUG_RESERVATION
        std::cout << SIMTIME << " servedReservation res=" << res->id << " taxi=" << taxi->getID() << " (running)\n";
#endif
        return; // was redispatch
    }
#ifdef DEBUG_RESERVATION
    std::cout << SIMTIME << " servedReservation res=" << res->id << " taxi=" << taxi->getID() << "\n";
#endif
    auto it = myGroupReservations.find(res->group);
    if (it == myGroupReservations.end()) {
        throw ProcessError(TL("Inconsistent group reservations."));
    }
    const auto& reservations = it->second.all();
    const auto it2 = std::find(reservations.begin(), reservations.end(), res);
    if (it2 == reservations.end()) {
        throw ProcessError(TL("Inconsistent group reservations (2)."));
    }
    myRunningReservations[res->group][res] = taxi;
    const_cast<Reservation*>(*it2)->state = Reservation::ASSIGNED;
    it->second.erase(it2);
    if (reservations.empty()) {
        myGroupReservations.erase(it);
    }
}


void
MSDispatch::swappedRunning(const Reservation* res, MSDevice_Taxi* taxi) {
#ifdef DEBUG_RESERVATION
    std::cout << SIMTIME << " swapped res=" << res->id << " old=" << myRunningReservations[res->group][res]->getID() << " new=" << taxi->getID() << "\n";
#endif
    myRunningReservations[res->group][res] = taxi;
}


void
MSDispatch::fulfilledReservation(const Reservation* res) {
#ifdef DEBUG_RESERVATION
    std::cout << SIMTIME << " fullfilled res=" << res->id << "\n";
#endif
    myRunningReservations[res->group].erase(res);
    if (myRunningReservations[res->group].empty()) {
        myRunningReservations.erase(res->group);
    }
    delete res;
}


SUMOAbstractRouter<MSEdge, SUMOVehicle>&
MSDispatch::getRouter() const {
    return myRoutingMode == 1 ? MSRoutingEngine::getRouterTT(0, SVC_TAXI) : MSNet::getInstance()->getRouterTT(0);
}


SUMOTime
MSDispatch::computePickupTime(SUMOTime t, const MSDevice_Taxi* taxi, const Reservation& res, SUMOAbstractRouter<MSEdge, SUMOVehicle>& router) {
    ConstMSEdgeVector edges;
    double fromPos = taxi->getHolder().getPositionOnLane() - NUMERICAL_EPS;
    const MSEdge* from = *taxi->getHolder().getRerouteOrigin();
    const bool originDiffers = from != taxi->getHolder().getEdge();
    router.compute(from, originDiffers ? 0 : fromPos, res.from, res.fromPos, &taxi->getHolder(), t, edges, true);
    if (edges.empty()) {
        return SUMOTime_MAX;
    } else {
        if (originDiffers) {
            assert(from == *(taxi->getHolder().getCurrentRouteEdge() + 1));
            edges.insert(edges.begin(), taxi->getHolder().getEdge());
        }
        return TIME2STEPS(router.recomputeCostsPos(edges, &taxi->getHolder(), fromPos, res.fromPos, t));
    }
}


bool
MSDispatch::isReachable(SUMOTime t, const MSDevice_Taxi* taxi, const Reservation& res, SUMOAbstractRouter<MSEdge, SUMOVehicle>& router) {
    ConstMSEdgeVector edges;
    router.compute(res.from, res.fromPos, res.to, res.toPos, &taxi->getHolder(), t, edges, true);
    return !edges.empty();
}


double
MSDispatch::computeDetourTime(SUMOTime t, SUMOTime viaTime, const MSDevice_Taxi* taxi,
                              const MSEdge* from, double fromPos,
                              const MSEdge* via, double viaPos,
                              const MSEdge* to, double toPos,
                              SUMOAbstractRouter<MSEdge, SUMOVehicle>& router,
                              double& timeDirect) {
    ConstMSEdgeVector edges;
    if (timeDirect < 0) {
        router.compute(from, fromPos, to, toPos, &taxi->getHolder(), t, edges, true);
        timeDirect = router.recomputeCostsPos(edges, &taxi->getHolder(), fromPos, toPos, t);
        edges.clear();
    }

    router.compute(from, fromPos, via, viaPos, &taxi->getHolder(), t, edges, true);
    const double start = STEPS2TIME(t);
    const double leg1 = router.recomputeCostsPos(edges, &taxi->getHolder(), fromPos, viaPos, t);
#ifdef DEBUG_DETOUR
    std::cout << "        leg1=" << toString(edges) << " startPos=" << fromPos << " toPos=" << viaPos << " time=" << leg1 << "\n";
#endif
    const double wait = MAX2(0.0, STEPS2TIME(viaTime) - (start + leg1));
    edges.clear();
    const SUMOTime timeContinue = TIME2STEPS(start + leg1 + wait);
    router.compute(via, viaPos, to, toPos, &taxi->getHolder(), timeContinue, edges, true);
    const double leg2 = router.recomputeCostsPos(edges, &taxi->getHolder(), viaPos, toPos, timeContinue);
    const double timeDetour = leg1 + wait + leg2;
#ifdef DEBUG_DETOUR
    std::cout << "        leg2=" << toString(edges) << " startPos=" << viaPos << " toPos=" << toPos << " time=" << leg2 << "\n";
    std::cout << "    t=" << STEPS2TIME(t) << " vt=" << STEPS2TIME(viaTime)
              << " from=" << from->getID() << " to=" << to->getID() << " via=" << via->getID()
              << " direct=" << timeDirect << " detour=" << timeDetour << " wait=" << wait << "\n";
#endif
    return timeDetour;
}


int
MSDispatch::remainingCapacity(const MSDevice_Taxi* taxi, const Reservation* res) {
    assert(res->persons.size() > 0);
    return ((*res->persons.begin())->isPerson()
            ? taxi->getHolder().getVehicleType().getPersonCapacity()
            : taxi->getHolder().getVehicleType().getContainerCapacity()) - (int)res->persons.size();
}


void
MSDispatch::saveState(OutputDevice& out, SUMOTime nextDispatch) const {
    out.openTag(SUMO_TAG_DISPATCHER);
    out.writeAttr(SUMO_ATTR_NEXT, nextDispatch);
    out.writeAttr(SUMO_ATTR_COUNT, myReservationCount);

    std::ostringstream internals;
    for (const auto& it : myRunningReservations) {
        for (const auto& item : it.second) {
            for (const MSTransportable* t : item.first->persons) {
                internals << t->getID() << " " << item.first->id << " ";
            }
        }
    }
    for (const auto& it : myGroupReservations) {
        for (const Reservation* res : it.second.all()) {
            for (const MSTransportable* t : res->persons) {
                internals << t->getID() << " " << res->id << " ";
            }
        }
    }
    out.writeAttr(SUMO_ATTR_CUSTOMERS, internals.str());
    out.closeTag();
}


void
MSDispatch::loadState(const SUMOSAXAttributes& attrs) {
    bool ok = true;
    myReservationCount = attrs.get<int>(SUMO_ATTR_COUNT, "dispatcher", ok);
    std::istringstream bis(attrs.getString(SUMO_ATTR_CUSTOMERS));
    std::string tID, rID;
    while (bis >> tID && bis >> rID) {
        myLoadedReservations[tID] = rID;
    }
}



/****************************************************************************/
