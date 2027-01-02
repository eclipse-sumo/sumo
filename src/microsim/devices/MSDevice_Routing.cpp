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
/// @file    MSDevice_Routing.cpp
/// @author  Michael Behrisch
/// @author  Daniel Krajzewicz
/// @author  Laura Bieker
/// @author  Christoph Sommer
/// @author  Jakob Erdmann
/// @date    Tue, 04 Dec 2007
///
// A device that performs vehicle rerouting based on current edge speeds
/****************************************************************************/
#include <config.h>

#include <algorithm>
#include <limits>
#include <microsim/MSNet.h>
#include <microsim/MSLane.h>
#include <microsim/MSEdge.h>
#include <microsim/MSEdgeControl.h>
#include <microsim/MSEventControl.h>
#include <microsim/MSGlobals.h>
#include <microsim/MSVehicleControl.h>
#include <mesosim/MEVehicle.h>
#include <utils/options/OptionsCont.h>
#include <utils/common/WrappingCommand.h>
#include <utils/common/StringUtils.h>
#include <utils/distribution/Distribution_Parameterized.h>
#include <utils/xml/SUMOSAXAttributes.h>
#include "MSRoutingEngine.h"
#include "MSDevice_Routing.h"


// ===========================================================================
// method definitions
// ===========================================================================
// ---------------------------------------------------------------------------
// static initialisation methods
// ---------------------------------------------------------------------------
void
MSDevice_Routing::insertOptions(OptionsCont& oc) {
    insertDefaultAssignmentOptions("rerouting", "Routing", oc);

    oc.doRegister("device.rerouting.period", new Option_String("0", "TIME"));
    oc.addSynonyme("device.rerouting.period", "device.routing.period", true);
    oc.addDescription("device.rerouting.period", "Routing", TL("The period with which the vehicle shall be rerouted"));

    oc.doRegister("device.rerouting.pre-period", new Option_String("60", "TIME"));
    oc.addSynonyme("device.rerouting.pre-period", "device.routing.pre-period", true);
    oc.addDescription("device.rerouting.pre-period", "Routing", TL("The rerouting period before depart"));

    oc.doRegister("device.rerouting.adaptation-weight", new Option_Float(0));
    oc.addSynonyme("device.rerouting.adaptation-weight", "device.routing.adaptation-weight", true);
    oc.addDescription("device.rerouting.adaptation-weight", "Routing", TL("The weight of prior edge weights for exponential moving average"));

    oc.doRegister("device.rerouting.adaptation-steps", new Option_Integer(180));
    oc.addSynonyme("device.rerouting.adaptation-steps", "device.routing.adaptation-steps", true);
    oc.addDescription("device.rerouting.adaptation-steps", "Routing", TL("The number of steps for moving average weight of prior edge weights"));

    oc.doRegister("device.rerouting.adaptation-interval", new Option_String("1", "TIME"));
    oc.addSynonyme("device.rerouting.adaptation-interval", "device.routing.adaptation-interval", true);
    oc.addDescription("device.rerouting.adaptation-interval", "Routing", TL("The interval for updating the edge weights"));

    oc.doRegister("device.rerouting.cch-update-threshold.factor", new Option_Float(1));
    oc.addDescription("device.rerouting.cch-update-threshold.factor", "Routing", TL("Only propagate an arc weight into the CCH metric if it changed by more than the given factor"));

    oc.doRegister("device.rerouting.cch-update-threshold.constant", new Option_String("0", "TIME"));
    oc.addDescription("device.rerouting.cch-update-threshold.constant", "Routing", TL("Only propagate an arc weight into the CCH metric if it changed by more than the given TIME"));
    oc.doRegister("device.rerouting.cch-ensemble", new Option_Integer(1));
    oc.addDescription("device.rerouting.cch-ensemble", "Routing", TL("Keep this many frozen weights.random-factor realizations (CCH metrics) per vehicle type and assign vehicles to them by a stable id hash"));

    oc.doRegister("device.rerouting.threshold.factor", new Option_Float(1));
    oc.addDescription("device.rerouting.threshold.factor", "Routing", TL("Only reroute if the new route is faster than the current route by the given factor"));

    oc.doRegister("device.rerouting.threshold.constant", new Option_String("0", "TIME"));
    oc.addDescription("device.rerouting.threshold.constant", "Routing", TL("Only reroute if the new route is faster than the current route by the given TIME"));

    oc.doRegister("device.rerouting.invalidation", new Option_Bool(false));
    oc.addDescription("device.rerouting.invalidation", "Routing", TL("Only perform a periodic reroute when the current route's remaining cost has drifted beyond the threshold (cheap re-scoring gate before the full reroute)"));

    oc.doRegister("device.rerouting.penalty.factor", new Option_String("1"));
    oc.addDescription("device.rerouting.penalty.factor", "Routing", TL("Penalize edges of previous routes by this factor or distribution when rerouting"));

    oc.doRegister("device.rerouting.penalty.decay", new Option_Float(0.5));
    oc.addDescription("device.rerouting.penalty.decay", "Routing", TL("Exponential decay factor in [0, 1] applied to prior route penalties on each rerouting step"));

    oc.doRegister("device.rerouting.with-taz", new Option_Bool(false));
    oc.addSynonyme("device.rerouting.with-taz", "device.routing.with-taz", true);
    oc.addSynonyme("device.rerouting.with-taz", "with-taz");
    oc.addDescription("device.rerouting.with-taz", "Routing", TL("Use zones (districts) as routing start- and endpoints"));

    oc.doRegister("device.rerouting.mode", new Option_String("0"));
    oc.addDescription("device.rerouting.mode", "Routing", TL("Set routing flags (8 ignores temporary blockages)"));

    oc.doRegister("device.rerouting.init-with-loaded-weights", new Option_Bool(false));
    oc.addDescription("device.rerouting.init-with-loaded-weights", "Routing", TL("Use weight files given with option --weight-files for initializing edge weights"));

    oc.doRegister("device.rerouting.threads", new Option_Integer(0));
    oc.addSynonyme("device.rerouting.threads", "routing-threads");
    oc.addDescription("device.rerouting.threads", "Routing", TL("The number of parallel execution threads used for rerouting"));

    oc.doRegister("device.rerouting.synchronize", new Option_Bool(false));
    oc.addDescription("device.rerouting.synchronize", "Routing", TL("Let rerouting happen at the same time for all vehicles"));

    oc.doRegister("device.rerouting.railsignal", new Option_Bool(false));
    oc.addDescription("device.rerouting.railsignal", "Routing", TL("Allow rerouting triggered by rail signals."));

    oc.doRegister("device.rerouting.bike-speeds", new Option_Bool(false));
    oc.addDescription("device.rerouting.bike-speeds", "Routing", TL("Compute separate average speeds for bicycles"));

    oc.doRegister("device.rerouting.output", new Option_FileName());
    oc.addDescription("device.rerouting.output", "Routing", TL("Save adapting weights to FILE"));
}


bool
MSDevice_Routing::checkOptions(OptionsCont& oc) {
    bool ok = true;
    if (!oc.isDefault("device.rerouting.adaptation-steps") && !oc.isDefault("device.rerouting.adaptation-weight")) {
        WRITE_ERROR(TL("Only one of the options 'device.rerouting.adaptation-steps' or 'device.rerouting.adaptation-weight' may be given."));
        ok = false;
    }
    if (oc.getFloat("weights.random-factor") < 1) {
        WRITE_ERROR(TL("weights.random-factor cannot be less than 1"));
        ok = false;
    }
    if (string2time(oc.getString("device.rerouting.adaptation-interval")) < 0) {
        WRITE_ERROR(TL("Negative value for device.rerouting.adaptation-interval!"));
        ok = false;
    }
    if (oc.getFloat("device.rerouting.adaptation-weight") < 0.  ||
            oc.getFloat("device.rerouting.adaptation-weight") > 1.) {
        WRITE_ERROR(TL("The value for device.rerouting.adaptation-weight must be between 0 and 1!"));
        ok = false;
    }
    std::string penaltyError;
    if (!Distribution_Parameterized::isValidDescription(oc.getString("device.rerouting.penalty.factor"), penaltyError)) {
        WRITE_ERRORF(TL("Invalid value '%' for device.rerouting.penalty.factor (%)."),
                     oc.getString("device.rerouting.penalty.factor"), penaltyError);
        ok = false;
    } else {
        const Distribution_Parameterized penaltyDist(oc.getString("device.rerouting.penalty.factor"));
        if (penaltyDist.getParameter(0) < 1. || penaltyDist.getMax() < 1.
                || (penaltyDist.getParameter(1) > 0.
                    && penaltyDist.getMin() != -std::numeric_limits<double>::infinity()
                    && penaltyDist.getMin() < 1.)) {
            WRITE_ERROR(TL("device.rerouting.penalty.factor cannot be less than 1"));
            ok = false;
        }
    }
    if (oc.getFloat("device.rerouting.penalty.decay") < 0. ||
            oc.getFloat("device.rerouting.penalty.decay") > 1.) {
        WRITE_ERROR(TL("The value for device.rerouting.penalty.decay must be between 0 and 1!"));
        ok = false;
    }
    if (!oc.isDefault("device.rerouting.penalty.factor")
            && (oc.getString("routing-algorithm") == "CH" || oc.getString("routing-algorithm") == "CHWrapper")) {
        WRITE_WARNING(TL("The option --device.rerouting.penalty.factor is not supported with CH/CHWrapper routing."));
    }
#ifndef HAVE_FOX
    if (oc.getInt("device.rerouting.threads") > 1) {
        WRITE_ERROR(TL("Parallel routing is only possible when compiled with Fox."));
        ok = false;
    }
#endif
    if (oc.getInt("threads") > 1 && oc.getInt("device.rerouting.threads") > 1 && oc.getInt("threads") != oc.getInt("device.rerouting.threads")) {
        WRITE_WARNING(TL("Adapting number of routing threads to number of simulation threads."));
    }
    return ok;
}


void
MSDevice_Routing::buildVehicleDevices(SUMOVehicle& v, std::vector<MSVehicleDevice*>& into) {
    const OptionsCont& oc = OptionsCont::getOptions();
    const bool equip = equippedByDefaultAssignmentOptions(oc, "rerouting", v, false);
    if (v.getParameter().wasSet(VEHPARS_FORCE_REROUTE) || equip) {
        // route computation is enabled
        // for implicitly equipped vehicles (trips, flows), option probability
        // can still be used to disable periodic rerouting after insertion for
        // parts of the fleet
        const SUMOTime period = (equip || (
                                     oc.isDefault("device.rerouting.probability") &&
                                     v.getFloatParam("device.rerouting.probability") == oc.getFloat("device.rerouting.probability"))
                                 ? v.getTimeParam("device.rerouting.period") : 0);
        const SUMOTime prePeriod = MAX2((SUMOTime)0, v.getTimeParam("device.rerouting.pre-period"));
        MSRoutingEngine::initWeightUpdate();
        // build the device
        into.push_back(new MSDevice_Routing(v, "routing_" + v.getID(), period, prePeriod));
    }
}


// ---------------------------------------------------------------------------
// MSDevice_Routing-methods
// ---------------------------------------------------------------------------
MSDevice_Routing::MSDevice_Routing(SUMOVehicle& holder, const std::string& id,
                                   SUMOTime period, SUMOTime preInsertionPeriod) :
    MSVehicleDevice(holder, id),
    myPeriod(period),
    myPreInsertionPeriod(preInsertionPeriod),
    myLastRouting(-1),
    mySkipRouting(-1),
    myRerouteCommand(nullptr),
    myRerouteRailSignal(holder.getBoolParam("device.rerouting.railsignal", true)),
    myLastEdgeEntryTime(-1),
    myRerouteAfterStop(false),
    myThresholdFactor(holder.getFloatParam("device.rerouting.threshold.factor", true, 1)),
    myThresholdTime(STEPS2TIME(holder.getTimeParam("device.rerouting.threshold.constant", true, 0))),
    myActive(true),
    myInvalidation(OptionsCont::getOptions().getBool("device.rerouting.invalidation")),
    myLastRouteCost(-1.),
    myPenaltyFactor(holder.getFloatParam("device.rerouting.penalty.factor", true, 1)),
    myPenaltyDecay(holder.getFloatParam("device.rerouting.penalty.decay", true, 0.5)) {
    if (myPenaltyFactor < 1.) {
        WRITE_WARNINGF(TL("Clamping device.rerouting.penalty.factor % to 1 for vehicle '%'."), myPenaltyFactor, holder.getID());
        myPenaltyFactor = 1.;
    }
    if (myPenaltyDecay < 0. || myPenaltyDecay > 1.) {
        WRITE_WARNINGF(TL("Clamping device.rerouting.penalty.decay % to [0, 1] for vehicle '%'."), myPenaltyDecay, holder.getID());
        myPenaltyDecay = MAX2(0., MIN2(1., myPenaltyDecay));
    }
    if (myPenaltyFactor > 1.) {
        MSRoutingEngine::enablePathPenalties();
    }
    if (myPreInsertionPeriod > 0 || holder.getParameter().wasSet(VEHPARS_FORCE_REROUTE)) {
        // we do always a pre insertion reroute for trips to fill the best lanes of the vehicle with somehow meaningful values (especially for deaprtLane="best")
        myRerouteCommand = new WrappingCommand<MSDevice_Routing>(this, &MSDevice_Routing::preInsertionReroute);
        // if we don't update the edge weights, we might as well reroute now and hopefully use our threads better
        const SUMOTime execTime = MSRoutingEngine::hasEdgeUpdates() ? holder.getParameter().depart : -1;
        MSNet::getInstance()->getInsertionEvents()->addEvent(myRerouteCommand, execTime);
    }
}


MSDevice_Routing::~MSDevice_Routing() {
    // make the rerouting command invalid if there is one
    if (myRerouteCommand != nullptr) {
        myRerouteCommand->deschedule();
    }
}


bool
MSDevice_Routing::notifyEnter(SUMOTrafficObject& veh, MSMoveReminder::Notification reason, const MSLane* enteredLane) {
    if (reason == MSMoveReminder::NOTIFICATION_DEPARTED) {
        if (myRerouteCommand == nullptr && myPreInsertionPeriod > 0 && myHolder.getDepartDelay() > myPreInsertionPeriod) {
            // Insertion has already chosen a lane. Keep the route origin and allow a new destination TAZ edge.
            const MSEdge* const sink = MSRoutingEngine::withTaz()
                                      ? MSEdge::dictionary(myHolder.getParameter().toTaz + "-sink")
                                      : nullptr;
            // this is happening in the run thread (not inbeginOfTimestepEvents) so we cannot safely use the threadPool
            myHolder.reroute(MSNet::getInstance()->getCurrentTimeStep(), "device.rerouting",
                             MSRoutingEngine::getRouterTT(myHolder.getRNGIndex(), myHolder.getVClass()),
                             true, false, false, sink);
        }
        // build repetition trigger if routing shall be done more often
        rebuildRerouteCommand(SIMSTEP + myPeriod);
    }
    const bool meso = MSGlobals::gUseMesoSim;
    if (MSGlobals::gWeightsSeparateTurns <= 0 || (!meso && enteredLane == nullptr)) {
        return false;
    }
    if (reason == MSMoveReminder::NOTIFICATION_JUNCTION) {
        const MSEdge& enteredEdge = meso ? *veh.getCurrentEdge() : enteredLane->getEdge();
        const SUMOTime time = meso ? static_cast<const MEVehicle&>(myHolder).getLastEntryTime() : SIMSTEP;
        if (myLastEdgeEntryTime >= 0 && enteredEdge.isInternal()) {
            // Store the travel time of the approach on the internal edge for this turn.
            MSRoutingEngine::addEdgeTravelTime(enteredEdge, time - myLastEdgeEntryTime);
        }
        myLastEdgeEntryTime = time;
    }
    return true;
}


bool
MSDevice_Routing::notifyLeave(SUMOTrafficObject& /* veh */, double /* lastPos */, MSMoveReminder::Notification reason,
                              const MSLane* /* enteredLane */) {
    if (MSGlobals::gUseMesoSim && (reason == MSMoveReminder::NOTIFICATION_TELEPORT
                               || reason == MSMoveReminder::NOTIFICATION_TELEPORT_CONTINUATION)) {
        myLastEdgeEntryTime = -1;
    }
    return true;
}


void
MSDevice_Routing::notifyStopEnded() {
    if (myRerouteAfterStop) {
        reroute(SIMSTEP);
        myRerouteAfterStop = false;
    }
}


void
MSDevice_Routing::rebuildRerouteCommand(SUMOTime start) {
    if (myRerouteCommand != nullptr) {
        myRerouteCommand->deschedule();
        myRerouteCommand = nullptr;
    }
    if (myPeriod > 0) {
        myRerouteCommand = new WrappingCommand<MSDevice_Routing>(this, &MSDevice_Routing::wrappedRerouteCommandExecute);
        if (OptionsCont::getOptions().getBool("device.rerouting.synchronize")) {
            start -= start % myPeriod;
        }
        // ensure stable sorting of events (for repeatable routing with randomness)
        myRerouteCommand->priority = (int)myHolder.getNumericalID();
        MSNet::getInstance()->getBeginOfTimestepEvents()->addEvent(myRerouteCommand, start);
    }
}


SUMOTime
MSDevice_Routing::preInsertionReroute(const SUMOTime currentTime) {
    if (mySkipRouting == currentTime) {
        return DELTA_T;
    }
    if (myPreInsertionPeriod == 0) {
        // the event will deschedule and destroy itself so it does not need to be stored
        myRerouteCommand = nullptr;
    }
    const MSEdge* source = *myHolder.getRoute().begin();
    const MSEdge* dest = myHolder.getRoute().getLastEdge();
    if (source->isTazConnector() && dest->isTazConnector() && myPenaltyFactor <= 1.) {
        ConstMSRoutePtr cached = MSRoutingEngine::getCachedRoute(std::make_pair(source, dest));
        if (cached != nullptr && cached->size() > 2) {
            myHolder.replaceRoute(cached, "device.rerouting", true);
            return myPreInsertionPeriod;
        }
    }
    try {
        std::string msg;
        if (myHolder.hasValidRouteStart(msg)) {
            reroute(currentTime, true);
        }
    } catch (ProcessError&) {
        myRerouteCommand = nullptr;
        throw;
    }
    // avoid repeated pre-insertion rerouting when the departure edge is fix and
    // the departure lane does not depend on the route
    if (myPreInsertionPeriod > 0 && !source->isTazConnector() && myHolder.getParameter().departLaneProcedure != DepartLaneDefinition::BEST_FREE) {
        myRerouteCommand = nullptr;
        return 0;
    }
    return myPreInsertionPeriod;
}


SUMOTime
MSDevice_Routing::wrappedRerouteCommandExecute(SUMOTime currentTime) {
    if (myHolder.isStopped()) {
        myRerouteAfterStop = true;
    } else {
        reroute(currentTime);
    }
    return myPeriod;
}


void
MSDevice_Routing::reroute(const SUMOTime currentTime, const bool onInit) {
    MSRoutingEngine::initEdgeWeights(myHolder.getVClass());
    //check whether the weights did change since the last reroute
    if ((myLastRouting > MSRoutingEngine::getLastAdaptation() && (onInit || myPenaltyFactor <= 1.)) || !myActive) {
        return;
    }
    // Invalidation gate: even when the metric changed, skip the (expensive)
    // reroute unless THIS vehicle's remaining route has actually degraded.
    // recomputeCosts is O(remaining-route length) array reads, far cheaper
    // than a shortest-path search. Only meaningful once the vehicle is on the
    // road with a concrete route (getCurrentRouteEdge is only valid then);
    // pre-insertion / onInit reroutes always run and don't track cost.
    const bool canGate = myInvalidation && !onInit && myHolder.isOnRoad() && myPenaltyFactor <= 1.;
    if (canGate && myLastRouteCost >= 0.) {
        MSVehicleRouter& router = MSRoutingEngine::getRouterTT(myHolder.getRNGIndex(), myHolder.getVClass());
        const ConstMSEdgeVector remaining(myHolder.getCurrentRouteEdge(), myHolder.getRoute().end());
        if (!remaining.empty()) {
            const double costNow = router.recomputeCosts(remaining, &myHolder, currentTime);
            if (costNow - myLastRouteCost <= myThresholdTime && costNow <= myLastRouteCost * myThresholdFactor) {
                myLastRouting = currentTime;  // route still good enough; skip the search
                myLastRouteCost = costNow;
                return;
            }
        }
    }
    if (myPenaltyFactor > 1. && (!onInit || (!myHolder.getParameter().wasSet(VEHPARS_FORCE_REROUTE) && myLastRouting < 0))) {
        updatePathPenalties(onInit);
    }
    myLastRouting = currentTime;
    MSRoutingEngine::reroute(myHolder, currentTime, "device.rerouting", onInit);
    if (myInvalidation && myHolder.isOnRoad()) {
        MSVehicleRouter& router = MSRoutingEngine::getRouterTT(myHolder.getRNGIndex(), myHolder.getVClass());
        const ConstMSEdgeVector remaining(myHolder.getCurrentRouteEdge(), myHolder.getRoute().end());
        myLastRouteCost = remaining.empty() ? -1. : router.recomputeCosts(remaining, &myHolder, currentTime);
    }
}


void
MSDevice_Routing::updatePathPenalties(const bool onInit) {
    if (myPenaltyDecay <= 0.) {
        myEdgePenalties.clear();
    } else if (myPenaltyDecay < 1.) {
        for (auto it = myEdgePenalties.begin(); it != myEdgePenalties.end(); ) {
            it->second *= myPenaltyDecay;
            if (it->second < NUMERICAL_EPS) {
                it = myEdgePenalties.erase(it);
            } else {
                ++it;
            }
        }
    }
    const MSRoute& route = myHolder.getRoute();
    if (route.size() < 3) {
        return;
    }
    const MSRouteIterator originIt = onInit ? route.begin() : myHolder.getRerouteOrigin();
    if (originIt == route.end()) {
        return;
    }
    const MSRouteIterator lastIt = route.end() - 1;
    const double excess = myPenaltyFactor - 1.;
    for (MSRouteIterator it = originIt + 1; it < lastIt; ++it) {
        const MSEdge* const edge = *it;
        if (!edge->isTazConnector() && !edge->isInternal()) {
            myEdgePenalties[edge] = excess;
        }
    }
}


bool
MSDevice_Routing::sufficientSaving(double oldCost, double newCost) {
    if (newCost == 0) {
        return true;
    }
    return (oldCost / newCost > myThresholdFactor) && (oldCost - newCost > myThresholdTime);
}


std::string
MSDevice_Routing::getParameter(const std::string& key) const {
    if (StringUtils::startsWith(key, "edge:")) {
        const std::string edgeID = key.substr(5);
        const MSEdge* edge = MSEdge::dictionary(edgeID);
        if (edge == nullptr) {
            throw InvalidArgument("Edge '" + edgeID + "' is invalid for parameter retrieval of '" + deviceName() + "'");
        }
        return toString(MSRoutingEngine::getEffort(edge, &myHolder, 0));
    } else if (key == "period") {
        return time2string(myPeriod);
    } else if (key == "penalty.factor") {
        return toString(myPenaltyFactor);
    } else if (key == "penalty.decay") {
        return toString(myPenaltyDecay);
    }
    throw InvalidArgument("Parameter '" + key + "' is not supported for device of type '" + deviceName() + "'");
}


void
MSDevice_Routing::setParameter(const std::string& key, const std::string& value) {
    double doubleValue;
    try {
        doubleValue = StringUtils::toDouble(value);
    } catch (NumberFormatException&) {
        throw InvalidArgument("Setting parameter '" + key + "' requires a number for device of type '" + deviceName() + "'");
    }
    if (StringUtils::startsWith(key, "edge:")) {
        const std::string edgeID = key.substr(5);
        const MSEdge* edge = MSEdge::dictionary(edgeID);
        if (edge == nullptr) {
            throw InvalidArgument("Edge '" + edgeID + "' is invalid for parameter setting of '" + deviceName() + "'");
        }
        MSRoutingEngine::setEdgeTravelTime(edge, doubleValue);
    } else if (key == "period") {
        myPeriod = TIME2STEPS(doubleValue);
        // re-schedule routing command
        rebuildRerouteCommand(SIMSTEP + myPeriod);
    } else if (key == "penalty.factor") {
        if (doubleValue < 1.) {
            throw InvalidArgument("Setting parameter 'penalty.factor' requires a value >= 1 for device of type '" + deviceName() + "'");
        }
        myPenaltyFactor = doubleValue;
        if (myPenaltyFactor > 1.) {
            MSRoutingEngine::enablePathPenalties();
        } else {
            myEdgePenalties.clear();
        }
    } else if (key == "penalty.decay") {
        if (doubleValue < 0. || doubleValue > 1.) {
            throw InvalidArgument("Setting parameter 'penalty.decay' requires a value in [0, 1] for device of type '" + deviceName() + "'");
        }
        myPenaltyDecay = doubleValue;
    } else {
        throw InvalidArgument("Setting parameter '" + key + "' is not supported for device of type '" + deviceName() + "'");
    }
}


void
MSDevice_Routing::saveState(OutputDevice& out) const {
    out.openTag(SUMO_TAG_DEVICE);
    out.writeAttr(SUMO_ATTR_ID, getID());
    std::vector<std::string> internals;
    internals.push_back(toString(myPeriod));
    internals.push_back(toString(myLastRouting));
    if (myPenaltyFactor > 1. || !myEdgePenalties.empty()) {
        internals.push_back(toString(myPenaltyFactor, 6));
        std::vector<std::pair<std::string, double> > sortedPenalties;
        sortedPenalties.reserve(myEdgePenalties.size());
        for (const auto& item : myEdgePenalties) {
            sortedPenalties.emplace_back(item.first->getID(), item.second);
        }
        std::sort(sortedPenalties.begin(), sortedPenalties.end());
        for (const auto& item : sortedPenalties) {
            internals.push_back(item.first);
            internals.push_back(toString(item.second, 6));
        }
    }
    out.writeAttr(SUMO_ATTR_STATE, toString(internals));
    out.closeTag();
}


void
MSDevice_Routing::loadState(const SUMOSAXAttributes& attrs) {
    std::istringstream bis(attrs.getString(SUMO_ATTR_STATE));
    bis >> myPeriod;
    bis >> myLastRouting;
    myEdgePenalties.clear();
    if (bis >> myPenaltyFactor) {
        if (myPenaltyFactor > 1.) {
            MSRoutingEngine::enablePathPenalties();
        }
        std::string edgeID;
        double excess;
        while (bis >> edgeID >> excess) {
            const MSEdge* const edge = MSEdge::dictionary(edgeID);
            if (edge != nullptr && excess > 0.) {
                myEdgePenalties[edge] = excess;
                MSRoutingEngine::enablePathPenalties();
            }
        }
    }
    if (myHolder.hasDeparted()) {
        SUMOTime offset = myPeriod;
        if (myPeriod > 0) {
            offset = ((SIMSTEP - myHolder.getDeparture()) % myPeriod);
            if (offset != 0) {
                offset = myPeriod - offset;
            }
        }
        rebuildRerouteCommand(SIMSTEP + offset);
    } else if (myRerouteCommand != nullptr && myLastRouting >= 0) {
        // the pre-insertion reroute scheduled by the constructor already happened before saving
        myRerouteCommand->deschedule();
        myRerouteCommand = nullptr;
        const MSEdge* source = *myHolder.getRoute().begin();
        if (myPreInsertionPeriod > 0 && (source->isTazConnector() || myHolder.getParameter().departLaneProcedure == DepartLaneDefinition::BEST_FREE)) {
            // repeated pre-insertion rerouting continues with its original phase
            myRerouteCommand = new WrappingCommand<MSDevice_Routing>(this, &MSDevice_Routing::preInsertionReroute);
            MSNet::getInstance()->getInsertionEvents()->addEvent(myRerouteCommand, myLastRouting + myPreInsertionPeriod);
        }
    }
}


/****************************************************************************/
