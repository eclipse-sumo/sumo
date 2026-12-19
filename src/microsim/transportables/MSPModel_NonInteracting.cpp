/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2014-2026 German Aerospace Center (DLR) and others.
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
/// @file    MSPModel_NonInteracting.cpp
/// @author  Jakob Erdmann
/// @date    Mon, 13 Jan 2014
///
// The pedestrian following model (prototype)
/****************************************************************************/
#include <config.h>

#include <cmath>
#include <algorithm>
#include <memory>
#include <utils/common/RandHelper.h>
#include <utils/geom/GeomHelper.h>
#include <utils/options/OptionsCont.h>
#include <utils/router/IntermodalNetwork.h>
#include <utils/router/PedestrianRouter.h>
#include <microsim/MSGlobals.h>
#include <microsim/MSNet.h>
#include <microsim/MSEdge.h>
#include <microsim/MSLane.h>
#include <microsim/MSLink.h>
#include <microsim/MSJunction.h>
#include <microsim/MSEventControl.h>
#include <microsim/traffic_lights/MSTrafficLightLogic.h>
#include "MSPModel_NonInteracting.h"


// ===========================================================================
// static members
// ===========================================================================
const double MSPModel_NonInteracting::CState::LATERAL_OFFSET(0);


// ===========================================================================
// MSPModel_NonInteracting method definitions
// ===========================================================================
MSPModel_NonInteracting::MSPModel_NonInteracting(const OptionsCont& oc, MSNet* net) :
    myNet(net),
    myNumActivePedestrians(0) {
    assert(myNet != 0);
    UNUSED_PARAMETER(oc);
}


MSPModel_NonInteracting::~MSPModel_NonInteracting() {
}


MSTransportableStateAdapter*
MSPModel_NonInteracting::add(MSTransportable* transportable, MSStageMoving* stage, SUMOTime now) {
    myNumActivePedestrians++;
    MoveToNextEdge* const cmd = new MoveToNextEdge(transportable, *stage, this);
    PState* const state = transportable->isPerson() ? new PState(cmd) : new CState(cmd);
    myNet->getBeginOfTimestepEvents()->addEvent(cmd, now + state->computeDuration(nullptr, *stage, now));
    return state;
}


MSTransportableStateAdapter*
MSPModel_NonInteracting::loadState(MSTransportable* transportable, MSStageMoving* stage, std::istringstream& in) {
    auto cmd = std::make_unique<MoveToNextEdge>(transportable, *stage, this);
    std::unique_ptr<PState> state(transportable->isPerson() ? new PState(cmd.get(), &in) : new CState(cmd.get(), &in));
    SUMOTime eventTime = state->getEventTime();
    if (transportable->isPerson() && stage->isWalk()) {
        const auto step = stage->getRouteStep();
        state->setEdgePositions(step == stage->getRoute().begin() ? nullptr : * (step - 1), *stage);
        state->addWaitingTime(cmd->loadState(in));
        if (cmd->isWaitingForSignal()) {
            eventTime = MAX2(eventTime, myNet->getCurrentTimeStep());
        }
    }
    myNumActivePedestrians++;
    myNet->getBeginOfTimestepEvents()->addEvent(cmd.release(), eventTime);
    return state.release();
}

void
MSPModel_NonInteracting::clearState() {
    myNumActivePedestrians = 0;
    mySignalRequests.clear();
}

void
MSPModel_NonInteracting::remove(MSTransportableStateAdapter* state) {
    myNumActivePedestrians--;
    PState* const pstate = dynamic_cast<PState*>(state);
    if (pstate != nullptr && pstate->getCommand() != nullptr) {
        pstate->getCommand()->abortWalk();
    }
}

int
MSPModel_NonInteracting::getSignalRequestCount(const MSLink* link) const {
    const auto request = mySignalRequests.find(link);
    return request == mySignalRequests.end() ? 0 : request->second;
}


// ---------------------------------------------------------------------------
// MSPModel_NonInteracting::MoveToNextEdge method definitions
// ---------------------------------------------------------------------------
namespace {
const MSLink*
crossingEntry(const MSEdge* crossing, bool reverse) {
    const MSLane* lane = crossing->getLanes().front();
    if (reverse) {
        const auto& outgoing = lane->getLinkCont();
        return outgoing.empty() ? nullptr : outgoing.front();
    }
    const auto& incoming = lane->getIncomingLanes();
    return incoming.empty() ? nullptr : incoming.front().viaLink;
}

bool
isActuated(const MSLink* link) {
    return link != nullptr && link->getTLLogic() != nullptr
           && link->getTLLogic()->getLogicType() == TrafficLightType::ACTUATED;
}

bool
hasActuatedCrossing(const MSJunction* junction) {
    for (const MSLane* lane : junction->getInternalLanes()) {
        const MSEdge* edge = &lane->getEdge();
        if (edge->isCrossing() && (isActuated(crossingEntry(edge, false)) || isActuated(crossingEntry(edge, true)))) {
            return true;
        }
    }
    return false;
}
}


MSPModel_NonInteracting::MoveToNextEdge::~MoveToNextEdge() {
    if (myState != nullptr) {
        myState->detachCommand();
    }
}


void
MSPModel_NonInteracting::MoveToNextEdge::findCrossings(double endPos, SUMOTime currentTime) {
    const MSEdge* from = myParent.getEdge();
    const MSEdge* to = myParent.getNextRouteEdge();
    if (to == nullptr || to == from) {
        return;
    }
    const MSJunction* junction = endPos == 0 ? from->getFromJunction() : from->getToJunction();
    const bool entersAtStart = to->getFromJunction() == junction;
    if (!entersAtStart && to->getToJunction() != junction) {
        return;
    }
    if (!hasActuatedCrossing(junction) || getSidewalk<MSEdge, MSLane>(from) == nullptr || getSidewalk<MSEdge, MSLane>(to) == nullptr) {
        return;
    }
    ConstMSEdgeVector path;
    myModel->myNet->getPedestrianRouter(0).compute(from, to, endPos, entersAtStart ? 0 : to->getLength(),
            myParent.getMaxSpeed(myTransportable), currentTime, junction, myTransportable->getVTypeParameter(), path, true);
    for (size_t i = 1; i < path.size(); ++i) {
        const MSEdge* crossing = path[i];
        if (crossing->isCrossing()) {
            const MSLink* reverse = crossingEntry(crossing, true);
            // The exit link can have a separate signal for pedestrians entering from that side.
            const MSLink* link = reverse != nullptr && reverse->getTLLogic() != nullptr
                                 && &reverse->getLane()->getEdge() == path[i - 1]
                                 ? reverse : crossingEntry(crossing, false);
            if (isActuated(link)) {
                myPendingCrossings.push_back(link);
            }
        }
    }
}


void
MSPModel_NonInteracting::MoveToNextEdge::setWaitingLink(const MSLink* link) {
    if (myWaitingLink == link) {
        return;
    }
    auto& requests = myModel->mySignalRequests;
    if (myWaitingLink != nullptr) {
        const auto request = requests.find(myWaitingLink);
        if (request != requests.end() && --request->second == 0) {
            requests.erase(request);
        }
    }
    myWaitingLink = link;
    if (link != nullptr) {
        ++requests[link];
    }
}


void
MSPModel_NonInteracting::MoveToNextEdge::abortWalk() {
    if (myWaitingSince >= 0 && myState != nullptr) {
        myState->addWaitingTime(MAX2(SUMOTime(0), myModel->myNet->getCurrentTimeStep() - myWaitingSince));
        myWaitingSince = -1;
    }
    setWaitingLink(nullptr);
    myTransportable = nullptr;
}


SUMOTime
MSPModel_NonInteracting::MoveToNextEdge::getWaitingTime() const {
    return myWaitingSince < 0 ? 0 : MAX2(SUMOTime(0), myModel->myNet->getCurrentTimeStep() - myWaitingSince);
}


void
MSPModel_NonInteracting::MoveToNextEdge::saveState(std::ostringstream& out, SUMOTime totalWaitingTime) const {
    if (totalWaitingTime > 0 || isWaitingForSignal()) {
        out << " " << totalWaitingTime << " " << myWaitingSince << " " << myPendingCrossings.size();
        for (const MSLink* link : myPendingCrossings) {
            const bool reverse = link->getLaneBefore()->isCrossing();
            const MSLane* crossing = reverse ? link->getLaneBefore() : link->getLane();
            out << " " << crossing->getEdge().getNumericalID() << " " << reverse;
        }
    }
}


SUMOTime
MSPModel_NonInteracting::MoveToNextEdge::loadState(std::istringstream& in) {
    SUMOTime totalWaitingTime = 0;
    if (!(in >> totalWaitingTime)) {
        return 0; // states saved before signal requests were supported
    }
    size_t count;
    in >> myWaitingSince >> count;
    const auto& edges = MSEdge::getAllEdges();
    if (!in || count > edges.size() || (count == 0) != (myWaitingSince < 0)) {
        throw ProcessError(TL("Invalid saved state for a non-interacting pedestrian at a crossing."));
    }
    for (size_t i = 0; i < count; ++i) {
        size_t edgeID;
        bool reverse;
        if (!(in >> edgeID >> reverse) || edgeID >= edges.size() || edges[edgeID] == nullptr
                || !edges[edgeID]->isCrossing()) {
            throw ProcessError(TL("Invalid crossing in the saved state for a non-interacting pedestrian."));
        }
        const MSLink* link = crossingEntry(edges[edgeID], reverse);
        if (link == nullptr) {
            throw ProcessError(TL("Invalid crossing link in the saved state for a non-interacting pedestrian."));
        }
        myPendingCrossings.push_back(link);
    }
    if (!myPendingCrossings.empty()) {
        setWaitingLink(myPendingCrossings.front());
    }
    return totalWaitingTime;
}


SUMOTime
MSPModel_NonInteracting::MoveToNextEdge::execute(SUMOTime currentTime) {
    if (myTransportable == nullptr) {
        return 0; // descheduled
    }
    if (myTransportable->isPerson() && myParent.isWalk()) {
        if (!isWaitingForSignal() && myState != nullptr) {
            findCrossings(myState->getEndPos(), currentTime);
        }
        while (!myPendingCrossings.empty()) {
            const MSLink* link = myPendingCrossings.front();
            if (link->haveRed() || link->haveYellow()) {
                setWaitingLink(link);
                if (myWaitingSince < 0) {
                    myWaitingSince = currentTime;
                }
                return DELTA_T;
            }
            myPendingCrossings.erase(myPendingCrossings.begin());
        }
        setWaitingLink(nullptr);
        if (myWaitingSince >= 0) {
            if (myState != nullptr) {
                myState->addWaitingTime(currentTime - myWaitingSince);
            }
            myWaitingSince = -1;
        }
    }
    const MSEdge* old = myParent.getEdge();
    const bool arrived = myParent.moveToNextEdge(myTransportable, currentTime, myParent.getPState()->getDirection());
    if (arrived) {
        myModel->registerArrived();
        return 0;
    }
    SUMOTime nextDuration = static_cast<PState*>(myParent.getPState())->computeDuration(old, myParent, currentTime);
    // first compute position on the new edge
    myParent.activateEntryReminders(myTransportable);
    if (myTransportable == nullptr) {
        return 0; // descheduled by rerouter on new edge
    }
    return nextDuration;
}


// ---------------------------------------------------------------------------
// MSPModel_NonInteracting::PState method definitions
// ---------------------------------------------------------------------------
MSPModel_NonInteracting::PState::PState(MoveToNextEdge* cmd, std::istringstream* in) : myCommand(cmd) {
    myCommand->setState(this);
    if (in != nullptr) {
        (*in) >> myLastEntryTime >> myCurrentDuration;
    }
}


MSPModel_NonInteracting::PState::~PState() {
    if (myCommand != nullptr) {
        myCommand->abortWalk();
        myCommand->detachState();
    }
}


SUMOTime
MSPModel_NonInteracting::PState::computeDuration(const MSEdge* prev, const MSStageMoving& stage, SUMOTime currentTime) {
    myLastEntryTime = currentTime;
    setEdgePositions(prev, stage);
    // ensure that a result > 0 is returned even if the walk ends immediately
    // adding 0.5ms is done to ensure proper rounding
    const MSTransportable* const transportable = myCommand == nullptr ? nullptr : myCommand->getTransportable();
    myCurrentDuration = MAX2((SUMOTime)1, TIME2STEPS(fabs(myCurrentEndPos - myCurrentBeginPos) / stage.getMaxSpeed(transportable)));
    // round to the next timestep to avoid systematic higher walking speed
    if ((myCurrentDuration % DELTA_T) > 0) {
        myCurrentDuration += DELTA_T;
    }
    return myCurrentDuration;
}


void
MSPModel_NonInteracting::PState::setEdgePositions(const MSEdge* prev, const MSStageMoving& stage) {
    const MSEdge* edge = stage.getEdge();
    const MSEdge* next = stage.getNextRouteEdge();
    int dir = UNDEFINED_DIRECTION;
    if (prev == nullptr) {
        myCurrentBeginPos = stage.getDepartPos();
    } else {
        // default to FORWARD if not connected
        dir = (edge->getToJunction() == prev->getToJunction() || edge->getToJunction() == prev->getFromJunction()) ? BACKWARD : FORWARD;
        myCurrentBeginPos = dir == FORWARD ? 0 : edge->getLength();
    }
    if (next == nullptr) {
        myCurrentEndPos = stage.getArrivalPos();
    } else {
        if (dir == UNDEFINED_DIRECTION) {
            // default to FORWARD if not connected
            dir = (edge->getFromJunction() == next->getFromJunction() || edge->getFromJunction() == next->getToJunction()) ? BACKWARD : FORWARD;
        }
        myCurrentEndPos = dir == FORWARD ? edge->getLength() : 0;
    }
}


double
MSPModel_NonInteracting::PState::getEdgePos(SUMOTime now) const {
    if (myCommand == nullptr || myCommand->isWaitingForSignal()) {
        return myCurrentEndPos;
    }
    //std::cout << SIMTIME << " lastEntryTime=" << myLastEntryTime << " pos=" << (myCurrentBeginPos + (myCurrentEndPos - myCurrentBeginPos) / myCurrentDuration * (now - myLastEntryTime)) << "\n";
    return myCurrentBeginPos + (myCurrentEndPos - myCurrentBeginPos) / (double)myCurrentDuration * (double)(now - myLastEntryTime);
}

int
MSPModel_NonInteracting::PState::getDirection() const {
    if (myCurrentBeginPos == myCurrentEndPos) {
        return UNDEFINED_DIRECTION;
    } else {
        return myCurrentBeginPos < myCurrentEndPos ? FORWARD : BACKWARD;
    }
}


Position
MSPModel_NonInteracting::PState::getPosition(const MSStageMoving& stage, SUMOTime now) const {
    const MSLane* lane = getSidewalk<MSEdge, MSLane>(stage.getEdge());
    if (lane == nullptr) {
        //std::string error = "Pedestrian '" + myCommand->myPerson->getID() + "' could not find sidewalk on edge '" + state.getEdge()->getID() + "', time="
        //    + time2string(MSNet::getInstance()->getCurrentTimeStep()) + ".";
        //if (!OptionsCont::getOptions().getBool("ignore-route-errors")) {
        //    throw ProcessError(error);
        //}
        lane = stage.getEdge()->getLanes().front();
    }
    const double lateral_offset = (lane->allowsVehicleClass(SVC_PEDESTRIAN) ? 0 : SIDEWALK_OFFSET
                                   * (MSGlobals::gLefthand ? -1 : 1));
    return stage.getLanePosition(lane, getEdgePos(now), lateral_offset);
}


double
MSPModel_NonInteracting::PState::getAngle(const MSStageMoving& stage, SUMOTime now) const {
    //std::cout << SIMTIME << " rawAngle=" << stage.getEdgeAngle(stage.getEdge(), getEdgePos(stage, now)) << " angle=" << stage.getEdgeAngle(stage.getEdge(), getEdgePos(stage, now)) + (myCurrentEndPos < myCurrentBeginPos ? 180 : 0) << "\n";
    double angle = stage.getEdgeAngle(stage.getEdge(), getEdgePos(now)) + (myCurrentEndPos < myCurrentBeginPos ? M_PI : 0);
    if (angle > M_PI) {
        angle -= 2 * M_PI;
    }
    return angle;
}


double
MSPModel_NonInteracting::PState::getSpeed(const MSStageMoving& stage) const {
    return myCommand == nullptr || myCommand->isWaitingForSignal() ? 0 : stage.getMaxSpeed(myCommand->getTransportable());
}


SUMOTime
MSPModel_NonInteracting::PState::getWaitingTime() const {
    return myCommand == nullptr ? 0 : myCommand->getWaitingTime();
}


SUMOTime
MSPModel_NonInteracting::PState::getTotalWaitingTime() const {
    return myTotalWaitingTime + getWaitingTime();
}


const MSEdge*
MSPModel_NonInteracting::PState::getNextEdge(const MSStageMoving& stage) const {
    return stage.getNextRouteEdge();
}


void
MSPModel_NonInteracting::PState::saveState(std::ostringstream& out) {
    out << " " << myLastEntryTime << " " << myCurrentDuration;
    if (myCommand != nullptr) {
        myCommand->saveState(out, myTotalWaitingTime);
    }
}


// ---------------------------------------------------------------------------
// MSPModel_NonInteracting::CState method definitions
// ---------------------------------------------------------------------------
MSPModel_NonInteracting::CState::CState(MoveToNextEdge* cmd, std::istringstream* in) : PState(cmd, in) {
}


Position
MSPModel_NonInteracting::CState::getPosition(const MSStageMoving& stage, SUMOTime now) const {
    const double dist = myCurrentBeginPosition.distanceTo2D(myCurrentEndPosition);    //distance between begin and end position of this tranship stage
    double pos = MIN2(STEPS2TIME(now - myLastEntryTime) * stage.getMaxSpeed(), dist);    //the container shall not go beyond its end position
    return PositionVector::positionAtOffset2D(myCurrentBeginPosition, myCurrentEndPosition, pos, 0);
}


double
MSPModel_NonInteracting::CState::getAngle(const MSStageMoving& stage, SUMOTime now) const {
    double angle = stage.getEdgeAngle(stage.getEdge(), getEdgePos(now)) + (myCurrentEndPos < myCurrentBeginPos ? 1.5 * M_PI : 0.5 * M_PI);
    if (angle > M_PI) {
        angle -= 2 * M_PI;
    }
    return angle;
}


SUMOTime
MSPModel_NonInteracting::CState::computeDuration(const MSEdge* /* prev */, const MSStageMoving& stage, SUMOTime currentTime) {
    myLastEntryTime = currentTime;

    myCurrentBeginPos = stage.getDepartPos();
    myCurrentEndPos = stage.getArrivalPos();

    const MSLane* fromLane = stage.getFromEdge()->getLanes().front(); //the lane the container starts from during its tranship stage
    myCurrentBeginPosition = stage.getLanePosition(fromLane, myCurrentBeginPos, LATERAL_OFFSET);
    const MSLane* toLane = stage.getEdges().back()->getLanes().front(); //the lane the container ends during its tranship stage
    myCurrentEndPosition = stage.getLanePosition(toLane, myCurrentEndPos, LATERAL_OFFSET);

    myCurrentDuration = MAX2((SUMOTime)1, TIME2STEPS(fabs(myCurrentEndPosition.distanceTo(myCurrentBeginPosition)) / stage.getMaxSpeed()));
    return myCurrentDuration;
}


/****************************************************************************/
