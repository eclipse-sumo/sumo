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
/// @file    MSWaitingOut.cpp
/// @author  Josh
/// @date    2026-12-14
///
// Output information about vehicle waiting episodes and their reasons
/****************************************************************************/
#include <config.h>

#include <algorithm>
#include <cmath>
#include <limits>
#include <set>
#include <utils/common/StdDefs.h>
#include <utils/common/SUMOXMLDefinitions.h>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/options/OptionsCont.h>
#include <utils/vehicle/SUMOVehicle.h>
#include <microsim/MSEdge.h>
#include <microsim/MSEdgeControl.h>
#include <microsim/MSGlobals.h>
#include <microsim/MSLane.h>
#include <microsim/MSLink.h>
#include <microsim/MSNet.h>
#include <microsim/MSStop.h>
#include <microsim/MSVehicle.h>
#include <microsim/MSVehicleType.h>
#include <microsim/cfmodels/MSCFModel.h>
#include <microsim/lcmodels/MSAbstractLaneChangeModel.h>
#include <microsim/traffic_lights/MSTrafficLightLogic.h>
#include <microsim/transportables/MSPModel.h>
#include <microsim/transportables/MSPerson.h>
#include <mesosim/MELoop.h>
#include <mesosim/MESegment.h>
#include <mesosim/MEVehicle.h>
#include "MSWaitingOut.h"


// ===========================================================================
// static member definitions
// ===========================================================================
MSWaitingOut* MSWaitingOut::myInstance = nullptr;


// ===========================================================================
// static method definitions
// ===========================================================================
void
MSWaitingOut::init() {
    if (OptionsCont::getOptions().isSet("waiting-output")) {
        myInstance = new MSWaitingOut(OptionsCont::getDeviceByOption("waiting-output"));
    }
}


void
MSWaitingOut::cleanup() {
    delete myInstance;
    myInstance = nullptr;
}


// ===========================================================================
// method definitions
// ===========================================================================
MSWaitingOut::MSWaitingOut(OutputDevice& dev) :
    myDevice(dev) {
}


MSWaitingOut::~MSWaitingOut() {}


void
MSWaitingOut::clearState() {
    std::lock_guard<std::mutex> lock(myMutex);
    myWaiting.clear();
    myPendingFinished.clear();
}


void
MSWaitingOut::waitingStarted(const MSVehicle* veh, SUMOTime time, double vSafe) {
    assert(veh != nullptr);
    std::string reason;
    std::string blocker;
    std::string tl;
    {
        std::lock_guard<std::mutex> lock(myMutex);
        auto it = myWaiting.find(veh);
        if (it != myWaiting.end()) {
            it->second.lastWaitStep = time;
            return;
        }
        determineReason(veh, vSafe, reason, blocker, tl);
        WaitingInfo info;
        info.id = veh->getID();
        info.type = veh->getVehicleType().getID();
        const MSLane* lane = veh->getLane();
        info.laneOrEdge = lane != nullptr ? lane->getID() : veh->getEdge()->getID();
        info.isMeso = false;
        info.pos = lane != nullptr ? MIN2(MAX2(0., veh->getPositionOnLane()), lane->getLength()) : veh->getPositionOnLane();
        info.started = time;
        info.lastWaitStep = time;
        info.reason = reason;
        info.blocker = blocker;
        info.tl = tl;
        myWaiting.emplace(veh, std::move(info));
    }
}


void
MSWaitingOut::waitingContinued(const MSVehicle* veh, SUMOTime time, double vSafe) {
    assert(veh != nullptr);
    std::lock_guard<std::mutex> lock(myMutex);
    auto it = myWaiting.find(veh);
    if (it == myWaiting.end()) {
        // Vehicle resumed waiting without an active record (e.g. after parking egress)
        std::string reason;
        std::string blocker;
        std::string tl;
        determineReason(veh, vSafe, reason, blocker, tl);
        WaitingInfo info;
        info.id = veh->getID();
        info.type = veh->getVehicleType().getID();
        const MSLane* lane = veh->getLane();
        info.laneOrEdge = lane != nullptr ? lane->getID() : veh->getEdge()->getID();
        info.isMeso = false;
        info.pos = lane != nullptr ? MIN2(MAX2(0., veh->getPositionOnLane()), lane->getLength()) : veh->getPositionOnLane();
        info.started = time;
        info.lastWaitStep = time;
        info.reason = reason;
        info.blocker = blocker;
        info.tl = tl;
        myWaiting.emplace(veh, std::move(info));
        return;
    }
    it->second.lastWaitStep = time;
    if (it->second.reason == "unknown") {
        std::string reason;
        std::string blocker;
        std::string tl;
        determineReason(veh, vSafe, reason, blocker, tl);
        if (reason != "unknown") {
            it->second.reason = reason;
            it->second.blocker = blocker;
            it->second.tl = tl;
        }
    }
}


void
MSWaitingOut::waitingStartedMeso(const MEVehicle* veh, const MESegment* onSegment, const MESegment* toSegment, SUMOTime time) {
    assert(veh != nullptr);
    std::lock_guard<std::mutex> lock(myMutex);
    auto it = myWaiting.find(veh);
    if (it != myWaiting.end()) {
        it->second.lastWaitStep = time;
        return;
    }
    std::string reason;
    std::string blocker;
    std::string tl;
    determineMesoReason(veh, onSegment, toSegment, reason, blocker, tl);
    WaitingInfo info;
    info.id = veh->getID();
    info.type = veh->getVehicleType().getID();
    info.laneOrEdge = onSegment != nullptr ? onSegment->getEdge().getID() : veh->getEdge()->getID();
    info.isMeso = true;
    info.pos = veh->getPositionOnLane();
    info.started = time;
    info.lastWaitStep = time;
    info.reason = reason;
    info.blocker = blocker;
    info.tl = tl;
    myWaiting.emplace(veh, std::move(info));
}


void
MSWaitingOut::waitingQueuedMeso(const MEVehicle* veh, const MESegment* onSegment, SUMOTime started,
                                const std::string& reason, const std::string& blocker) {
    assert(veh != nullptr);
    std::lock_guard<std::mutex> lock(myMutex);
    auto it = myWaiting.find(veh);
    if (it != myWaiting.end()) {
        return;
    }
    WaitingInfo info;
    info.id = veh->getID();
    info.type = veh->getVehicleType().getID();
    info.laneOrEdge = onSegment != nullptr ? onSegment->getEdge().getID() : veh->getEdge()->getID();
    info.isMeso = true;
    info.pos = veh->getPositionOnLane();
    info.started = started;
    info.lastWaitStep = started;
    info.reason = reason;
    info.blocker = blocker;
    myWaiting.emplace(veh, std::move(info));
}


void
MSWaitingOut::waitingEnded(const SUMOVehicle* veh, SUMOTime time, bool simEnd) {
    assert(veh != nullptr);
    std::lock_guard<std::mutex> lock(myMutex);
    auto it = myWaiting.find(veh);
    if (it == myWaiting.end()) {
        return;
    }
    FinishedWaiting fw;
    fw.info = std::move(it->second);
    myWaiting.erase(it);
    fw.simEnd = simEnd;
    if (simEnd) {
        fw.ended = -1;
        fw.duration = MAX2(SUMOTime(0), SIMSTEP - fw.info.started);
        if (fw.duration > 0 || !fw.info.isMeso) {
            writeEntry(fw);
        }
    } else {
        if (fw.info.isMeso) {
            fw.ended = time;
        } else {
            fw.ended = MAX2(time, fw.info.lastWaitStep + DELTA_T);
        }
        fw.duration = fw.ended - fw.info.started;
        if (fw.duration > 0) {
            myPendingFinished.push_back(std::move(fw));
        }
    }
}


void
MSWaitingOut::flush() {
    std::vector<FinishedWaiting> toWrite;
    {
        std::lock_guard<std::mutex> lock(myMutex);
        if (myPendingFinished.empty()) {
            return;
        }
        toWrite.swap(myPendingFinished);
    }
    std::sort(toWrite.begin(), toWrite.end(), [](const FinishedWaiting& a, const FinishedWaiting& b) {
        if (a.ended != b.ended) {
            return a.ended < b.ended;
        }
        if (a.info.started != b.info.started) {
            return a.info.started < b.info.started;
        }
        return a.info.id < b.info.id;
    });
    for (const FinishedWaiting& entry : toWrite) {
        writeEntry(entry);
    }
}


void
MSWaitingOut::generateOutputForUnfinished() {
    flush();
    std::vector<FinishedWaiting> unfinished;
    std::set<const SUMOVehicle*> alreadyEmitted;
    {
        std::lock_guard<std::mutex> lock(myMutex);
        for (auto& item : myWaiting) {
            alreadyEmitted.insert(item.first);
            if (item.second.isMeso && item.second.started >= SIMSTEP) {
                continue;
            }
            FinishedWaiting fw;
            fw.info = std::move(item.second);
            fw.ended = -1;
            fw.duration = MAX2(SUMOTime(0), SIMSTEP - fw.info.started);
            fw.simEnd = true;
            if (fw.duration > 0 || !fw.info.isMeso) {
                unfinished.push_back(std::move(fw));
            }
        }
        myWaiting.clear();
    }
    if (MSGlobals::gUseMesoSim && MSGlobals::gMesoNet != nullptr) {
        // Also capture mesoscopic vehicles queued behind a blocked or stopped leader on the same segment
        const MSEdgeControl& ec = MSNet::getInstance()->getEdgeControl();
        for (const MSEdge* const edge : ec.getEdges()) {
            for (const MESegment* seg = MSGlobals::gMesoNet->getSegmentForEdge(*edge); seg != nullptr; seg = seg->getNextSegment()) {
                for (int qIdx = 0; qIdx < seg->numQueues(); ++qIdx) {
                    const std::vector<MEVehicle*>& queue = seg->getQueue(qIdx);
                    const int qSize = (int)queue.size();
                    // Queue is stored in reverse order: queue[qSize - 1] is the head
                    for (int i = qSize - 2; i >= 0; --i) {
                        const MEVehicle* const veh = queue[i];
                        const MEVehicle* const leader = queue[i + 1];
                        if (alreadyEmitted.count(veh) == 0 && !veh->isStopped() && veh->getEventTime() < SIMSTEP) {
                            FinishedWaiting fw;
                            fw.info.id = veh->getID();
                            fw.info.type = veh->getVehicleType().getID();
                            fw.info.laneOrEdge = edge->getID();
                            fw.info.isMeso = true;
                            fw.info.pos = veh->getPositionOnLane();
                            fw.info.started = veh->getEventTime();
                            fw.info.lastWaitStep = SIMSTEP;
                            fw.info.reason = leader->isStopped() ? "stoppedVehicle" : "queued";
                            fw.info.blocker = leader->getID();
                            fw.ended = -1;
                            fw.duration = SIMSTEP - veh->getEventTime();
                            fw.simEnd = true;
                            unfinished.push_back(std::move(fw));
                        }
                    }
                }
            }
        }
    }
    std::sort(unfinished.begin(), unfinished.end(), [](const FinishedWaiting& a, const FinishedWaiting& b) {
        if (a.info.started != b.info.started) {
            return a.info.started < b.info.started;
        }
        return a.info.id < b.info.id;
    });
    for (const FinishedWaiting& entry : unfinished) {
        writeEntry(entry);
    }
}


void
MSWaitingOut::writeEntry(const FinishedWaiting& entry) {
    const WaitingInfo& info = entry.info;
    myDevice.openTag("waiting");
    myDevice.writeAttr(SUMO_ATTR_ID, info.id);
    myDevice.writeAttr(SUMO_ATTR_TYPE, info.type);
    if (info.isMeso) {
        myDevice.writeAttr(SUMO_ATTR_EDGE, info.laneOrEdge);
    } else {
        myDevice.writeAttr(SUMO_ATTR_LANE, info.laneOrEdge);
    }
    myDevice.writeAttr(SUMO_ATTR_POSITION, info.pos);
    myDevice.writeAttr(SUMO_ATTR_STARTED, time2string(info.started));
    myDevice.writeAttr(SUMO_ATTR_ENDED, entry.simEnd ? "-1" : time2string(entry.ended));
    myDevice.writeAttr(SUMO_ATTR_DURATION, time2string(entry.duration));
    myDevice.writeAttr("reason", info.reason);
    if (!info.blocker.empty()) {
        myDevice.writeAttr("blocker", info.blocker);
    }
    if (!info.tl.empty()) {
        myDevice.writeAttr(SUMO_ATTR_TLID, info.tl);
    }
    myDevice.closeTag();
}


void
MSWaitingOut::determineReason(const MSVehicle* veh, double vSafe,
                              std::string& reason, std::string& blocker, std::string& tl) const {
    reason = "unknown";
    blocker.clear();
    tl.clear();

    const MSLane* lane = veh->getLane();
    if (lane == nullptr) {
        if (veh->isRemoteControlled()) {
            reason = "traci";
        }
        return;
    }

    // 1. Idling while waiting to re-enter the road from a parking stop
    if (veh->isIdling()) {
        reason = "parkingEgress";
        const double pos = veh->getPositionOnLane();
        const double backPos = pos - veh->getVehicleType().getLength();
        const MSLane::VehCont& vehs = lane->getVehiclesSecure();
        const MSVehicle* nearest = nullptr;
        double minDist = std::numeric_limits<double>::max();
        for (const MSVehicle* cand : vehs) {
            if (cand == veh) {
                continue;
            }
            const double cFront = cand->getPositionOnLane();
            const double cBack = cand->getBackPositionOnLane(lane);
            double d = 0.;
            if (cFront < backPos) {
                d = backPos - cFront;
            } else if (cBack > pos) {
                d = cBack - pos;
            }
            if (d < minDist) {
                minDist = d;
                nearest = cand;
            }
        }
        lane->releaseVehicles();
        if (nearest != nullptr) {
            blocker = nearest->getID();
        }
        return;
    }

    // 2. TraCI forced halting or remote control
    if (veh->isRemoteControlled() || veh->getSpeedWithoutTraciInfluence() > SUMO_const_haltingSpeed) {
        reason = "traci";
        return;
    }

    const MSCFModel& cfModel = veh->getCarFollowModel();
    const double prevSpeed = veh->getPreviousSpeed();
    const double prevPos = veh->getPositionOnLane() - veh->getLastStepDist();
    const double speedThreshold = MAX2(SUMO_const_haltingSpeed, vSafe) + NUMERICAL_EPS;
    const double minGap = veh->getVehicleType().getMinGap();

    // 3. Same-lane vehicle leader ahead
    {
        const MSLane::VehCont& vehs = lane->getVehiclesSecure();
        const MSVehicle* sameLaneLeader = nullptr;
        double sameLaneGap = std::numeric_limits<double>::max();
        const double egoRight = veh->getRightSideOnLane(lane);
        const double egoLeft = egoRight + veh->getVehicleType().getWidth();
        for (auto it = vehs.begin(); it != vehs.end(); ++it) {
            const MSVehicle* cand = *it;
            if (cand == veh) {
                continue;
            }
            const double candPrevBack = cand->getBackPositionOnLane(lane) - cand->getLastStepDist();
            if (cand->getPositionOnLane() > veh->getPositionOnLane() || candPrevBack >= prevPos - NUMERICAL_EPS) {
                if (MSGlobals::gLateralResolution > 0) {
                    const double cRight = cand->getRightSideOnLane(lane);
                    const double cLeft = cRight + cand->getVehicleType().getWidth();
                    if (cLeft <= egoRight || egoLeft <= cRight) {
                        continue;
                    }
                }
                const double gap = candPrevBack - prevPos - minGap;
                if (gap < sameLaneGap) {
                    sameLaneGap = gap;
                    sameLaneLeader = cand;
                }
            }
        }
        lane->releaseVehicles();
        if (sameLaneLeader != nullptr) {
            const double vFollow = cfModel.followSpeed(
                                       veh, prevSpeed, MAX2(0., sameLaneGap),
                                       sameLaneLeader->getPreviousSpeed(),
                                       sameLaneLeader->getCarFollowModel().getMaxDecel());
            if (vFollow <= speedThreshold) {
                reason = sameLaneLeader->isStopped() ? "stoppedVehicle" : "queued";
                blocker = sameLaneLeader->getID();
                return;
            }
        }
    }

    // 4. Pedestrian directly ahead on the same lane
    if (lane->getEdge().getPersons().size() > 0 && lane->hasPedestrians()) {
        const double stopTime = MAX2(1.0, ceil(prevSpeed / MAX2(NUMERICAL_EPS, cfModel.getMaxDecel())));
        PersonDist pedLeader = lane->nextBlocking(
                                   prevPos,
                                   veh->getRightSideOnLane(lane),
                                   veh->getRightSideOnLane(lane) + veh->getVehicleType().getWidth(),
                                   stopTime);
        if (pedLeader.first != nullptr) {
            const double stopSpeed = cfModel.stopSpeed(veh, prevSpeed, MAX2(0., pedLeader.second - minGap));
            if (stopSpeed <= speedThreshold) {
                reason = "pedestrian";
                blocker = pedLeader.first->getID();
                return;
            }
        }
    }

    // 5. Shadow-lane leader during continuous/sublane lane changes
    const MSLane* shadowLane = veh->getLaneChangeModel().getShadowLane();
    if (shadowLane != nullptr && &shadowLane->getEdge() == &lane->getEdge()) {
        const MSLane::VehCont& sVehs = shadowLane->getVehiclesSecure();
        const MSVehicle* shadowLeader = nullptr;
        double shadowGap = std::numeric_limits<double>::max();
        for (const MSVehicle* cand : sVehs) {
            if (cand == veh) {
                continue;
            }
            const double candPrevBack = cand->getBackPositionOnLane(shadowLane) - cand->getLastStepDist();
            if (candPrevBack >= prevPos - NUMERICAL_EPS) {
                const double gap = candPrevBack - prevPos - minGap;
                if (gap < shadowGap) {
                    shadowGap = gap;
                    shadowLeader = cand;
                }
            }
        }
        shadowLane->releaseVehicles();
        if (shadowLeader != nullptr) {
            const double vFollow = cfModel.followSpeed(
                                       veh, prevSpeed, MAX2(0., shadowGap),
                                       shadowLeader->getPreviousSpeed(),
                                       shadowLeader->getCarFollowModel().getMaxDecel());
            if (vFollow <= speedThreshold) {
                reason = shadowLeader->isStopped() ? "stoppedVehicle" : "queued";
                blocker = shadowLeader->getID();
                return;
            }
        }
    }

    // 6. Inspect planned drive items (traffic lights, rail signals, minor links, crossings, keepClear, stops, wrong lane)
    const MSVehicle::DriveItemVector& lfLinks = veh->myLFLinkLanes;
    for (int idx = 0; idx < (int)lfLinks.size(); ++idx) {
        const MSVehicle::DriveProcessItem& dpi = lfLinks[idx];
        MSLink* const link = dpi.myLink;
        if (link == nullptr) {
            // Approaching a blocked stopping place on the current edge
            if (veh->hasStops() && dpi.myVLinkWait <= speedThreshold) {
                const MSStop& stop = veh->getNextStop();
                if (!stop.reached && (stop.parkingarea != nullptr || stop.busstop != nullptr
                                      || stop.containerstop != nullptr || stop.chargingStation != nullptr)) {
                    reason = "stoppingPlace";
                    return;
                }
            }
            // Wrong lane (strategic lane change blocked) or disconnected route
            if (veh->succEdge(1) != nullptr && !lane->appropriate(veh)) {
                reason = "wrongLane";
                const int bestOffset = veh->getBestLaneOffset();
                if (bestOffset != 0) {
                    const MSLane* targetLane = lane->getParallelLane(bestOffset > 0 ? 1 : -1);
                    if (targetLane != nullptr) {
                        const MSLane::VehCont& tVehs = targetLane->getVehiclesSecure();
                        const double egoBack = veh->getBackPositionOnLane(lane);
                        const MSVehicle* blockCand = nullptr;
                        double minDist = std::numeric_limits<double>::max();
                        for (const MSVehicle* cand : tVehs) {
                            const double cFront = cand->getPositionOnLane();
                            const double cBack = cand->getBackPositionOnLane(targetLane);
                            double d = 0.;
                            if (cFront < egoBack) {
                                d = egoBack - cFront;
                            } else if (cBack > veh->getPositionOnLane()) {
                                d = cBack - veh->getPositionOnLane();
                            }
                            if (d < minDist) {
                                minDist = d;
                                blockCand = cand;
                            }
                        }
                        targetLane->releaseVehicles();
                        if (blockCand != nullptr) {
                            blocker = blockCand->getID();
                        }
                    }
                }
                return;
            }
            break;
        }

        const bool canBrake = (dpi.myDistance > cfModel.brakeGap(prevSpeed, cfModel.getMaxDecel(), 0.)
                               || (MSGlobals::gSemiImplicitEulerUpdate && prevSpeed < ACCEL2SPEED(cfModel.getMaxDecel())));
        const bool beyondStopLine = link->getLaneBefore() != nullptr
                                    && dpi.myDistance < link->getLaneBefore()->getVehicleStopOffset(veh);
        const bool ignoreRedLink = veh->ignoreRed(link, canBrake) || beyondStopLine;

        // 6a. Red or yellow traffic light / rail signal
        if ((link->haveRed() || link->haveYellow()) && !ignoreRedLink && dpi.myVLinkWait <= speedThreshold) {
            const MSTrafficLightLogic* tll = link->getTLLogic();
            if (tll != nullptr) {
                tl = tll->getID();
                if (tll->getLogicType() == TrafficLightType::RAIL_SIGNAL) {
                    reason = "railSignal";
                    const MSTrafficLightLogic::VehicleVector blockingVehs =
                        const_cast<MSTrafficLightLogic*>(tll)->getBlockingVehicles(link->getTLIndex());
                    if (!blockingVehs.empty()) {
                        blocker = blockingVehs.front()->getID();
                    }
                    return;
                }
            }
            reason = "redLight";
            return;
        }

        // 6b. Vehicles or pedestrians already inside the junction on this link
        std::vector<const MSPerson*> blockingPersons;
        const MSLink::LinkLeaders linkLeaders = link->getLeaderInfo(veh, dpi.myDistance, &blockingPersons);
        for (const MSLink::LinkLeader& ll : linkLeaders) {
            const MSVehicle* jLeader = ll.vehAndGap.first;
            if (jLeader == nullptr) {
                if (!blockingPersons.empty()) {
                    const MSPerson* bestPed = blockingPersons.front();
                    for (const MSPerson* p : blockingPersons) {
                        if (p->getID() < bestPed->getID()) {
                            bestPed = p;
                        }
                    }
                    reason = "pedestrian";
                    blocker = bestPed->getID();
                    return;
                }
                if (dpi.myVLinkWait <= speedThreshold) {
                    reason = "pedestrian";
                    return;
                }
            } else if (jLeader != veh && (veh->isLeader(link, jLeader, ll.vehAndGap.second) || ll.inTheWay())) {
                const double vJ = cfModel.followSpeed(
                                      veh, prevSpeed, MAX2(0., ll.vehAndGap.second),
                                      jLeader->getPreviousSpeed(),
                                      jLeader->getCarFollowModel().getMaxDecel());
                if (vJ <= speedThreshold || !dpi.mySetRequest) {
                    if (jLeader->isStopped()) {
                        reason = "stoppedVehicle";
                    } else if (!link->havePriority()
                               && jLeader->getLane() != nullptr
                               && jLeader->getLane()->getLogicalPredecessorLane() != lane) {
                        reason = "minorLink";
                    } else {
                        reason = "queued";
                    }
                    blocker = jLeader->getID();
                    return;
                }
            }
        }

        // 6c. Approaching foe vehicle or pedestrian on minor / zipper / sublane link
        if (dpi.mySetRequest && dpi.myVLinkWait <= speedThreshold) {
            const SUMOTrafficObject* foe = link->getBlockingFoe(
                                               dpi.myArrivalTime, dpi.myArrivalSpeed, dpi.getLeaveSpeed(),
                                               veh->getVehicleType().getLength(),
                                               canBrake ? veh->getImpatience() : 1.,
                                               cfModel.getMaxDecel(),
                                               veh->getWaitingTimeFor(link),
                                               veh->getLateralPositionOnLane(),
                                               veh, dpi.myDistance);
            if (foe != nullptr) {
                reason = foe->isVehicle() ? "minorLink" : "pedestrian";
                blocker = foe->getID();
                return;
            }
            const LinkState ls = link->getState();
            if (ls == LINKSTATE_STOP || ls == LINKSTATE_ALLWAY_STOP) {
                reason = "minorLink";
                return;
            }
            if (!link->havePriority() && !link->lastWasContMajor() && !link->isCont()
                    && dpi.myDistance > link->getFoeVisibilityDistance()
                    && dpi.myVLinkPass > speedThreshold) {
                reason = "minorLink";
                return;
            }
        }

        // 6d. Rewound link request (keepClear / full downstream lane / RBL deadlock)
        if (!dpi.mySetRequest && dpi.myVLinkWait <= speedThreshold) {
            const MSVehicle* downBlocker = nullptr;
            for (int k = idx; k < (int)lfLinks.size() && downBlocker == nullptr; ++k) {
                const MSLink* candLink = lfLinks[k].myLink;
                if (candLink == nullptr) {
                    break;
                }
                const MSLane* viaLane = candLink->getViaLane();
                if (viaLane != nullptr) {
                    const MSVehicle* cand = viaLane->getLastAnyVehicle();
                    if (cand != nullptr && cand != veh) {
                        downBlocker = cand;
                        break;
                    }
                }
                const MSLane* targetLane = candLink->getLane();
                if (targetLane != nullptr) {
                    const MSVehicle* cand = targetLane->getLastAnyVehicle();
                    if (cand != nullptr && cand != veh) {
                        downBlocker = cand;
                        break;
                    }
                    if (targetLane->getBidiLane() != nullptr) {
                        const MSVehicle* oncoming = targetLane->getBidiLane()->getFirstFullVehicle();
                        if (oncoming != nullptr && oncoming != veh) {
                            reason = "minorLink";
                            blocker = oncoming->getID();
                            return;
                        }
                    }
                }
            }
            if (downBlocker != nullptr) {
                reason = downBlocker->isStopped() ? "stoppedVehicle" : "queued";
                blocker = downBlocker->getID();
                return;
            }
            if (link->getState() == LINKSTATE_EQUAL) {
                const auto rblFoe = link->getFirstApproachingFoe(link);
                if (rblFoe.first != nullptr) {
                    reason = "minorLink";
                    blocker = rblFoe.first->getID();
                    return;
                }
            }
            if (!link->havePriority() && !link->isCont()) {
                reason = "minorLink";
                return;
            }
        }
    }

    // 7. Consecutive-lane leader fallback (e.g. close downstream vehicle across open link)
    {
        const double lookahead = MAX2(10.0, cfModel.brakeGap(prevSpeed) + minGap + 5.0);
        const std::pair<const MSVehicle* const, double> leaderInfo = veh->getLeader(lookahead, true);
        if (leaderInfo.first != nullptr && leaderInfo.first != veh) {
            const double vFollow = cfModel.followSpeed(
                                       veh, prevSpeed, MAX2(0., leaderInfo.second),
                                       leaderInfo.first->getPreviousSpeed(),
                                       leaderInfo.first->getCarFollowModel().getMaxDecel());
            if (vFollow <= speedThreshold) {
                reason = leaderInfo.first->isStopped() ? "stoppedVehicle" : "queued";
                blocker = leaderInfo.first->getID();
                return;
            }
        }
    }

    // 8. Cooperative yielding to a vehicle blocked from urgent lane-changing onto this lane
    if (lane->getEdge().hasLaneChanger() && !veh->getLaneChangeModel().isOpposite()) {
        const int lcState = veh->getLaneChangeModel().getOwnState();
        const std::pair<double, SUMOTime> backAndWaiting = lane->getEdge().getLastBlocked(lane->getIndex());
        const double seen = lane->getLength() - prevPos;
        const double vHelp = veh->getLaneChangeModel().getCooperativeHelpSpeed(lane, seen);
        const bool coopYield = (vHelp <= speedThreshold)
                               || ((lcState & (LCA_AMBLOCKINGFOLLOWER | LCA_AMBACKBLOCKER | LCA_AMBACKBLOCKER_STANDING)) != 0)
                               || (backAndWaiting.second >= veh->getLaneChangeModel().getCooperativeHelpTime()
                                   && veh->getLaneChangeModel().getCooperativeHelpTime() >= 0
                                   && cfModel.stopSpeed(veh, prevSpeed, MAX2(0., backAndWaiting.first - prevPos - minGap)) <= speedThreshold);
        if (coopYield) {
            reason = "laneChange";
            const MSVehicle* blockedCand = nullptr;
            double bestDist = std::numeric_limits<double>::max();
            const double refPos = backAndWaiting.second >= 0 ? backAndWaiting.first : veh->getPositionOnLane();
            for (const int dir : {-1, 1}) {
                const MSLane* neigh = lane->getParallelLane(dir);
                if (neigh == nullptr) {
                    continue;
                }
                const MSLane::VehCont& nVehs = neigh->getVehiclesSecure();
                for (const MSVehicle* cand : nVehs) {
                    const double d = fabs(cand->getBackPositionOnLane(neigh) - refPos);
                    if (d < bestDist) {
                        bestDist = d;
                        blockedCand = cand;
                    }
                }
                neigh->releaseVehicles();
            }
            if (blockedCand != nullptr) {
                blocker = blockedCand->getID();
            }
            return;
        }
    }

    // 9. Halting lane speed limit
    if (lane->getVehicleMaxSpeed(veh) <= SUMO_const_haltingSpeed) {
        reason = "speedLimit";
        return;
    }
}


void
MSWaitingOut::determineMesoReason(const MEVehicle* veh, const MESegment* onSegment, const MESegment* toSegment,
                                  std::string& reason, std::string& blocker, std::string& tl) const {
    reason = "unknown";
    blocker.clear();
    tl.clear();

    if (veh->getQueIndex() == MESegment::PARKING_QUEUE) {
        reason = "parkingEgress";
        if (onSegment != nullptr && onSegment->numQueues() > 0) {
            const std::vector<MEVehicle*>& queue = onSegment->getQueue(0);
            if (!queue.empty()) {
                blocker = queue.front()->getID();
            }
        }
        return;
    }

    if (!MESegment::isInvalid(onSegment) && !MESegment::isInvalid(toSegment)
            && &onSegment->getEdge() != &toSegment->getEdge()
            && veh->succEdge(1) != nullptr
            && veh->getEdge()->allowedLanes(*veh->succEdge(1), veh->getVClass()) == nullptr) {
        reason = "wrongLane";
        return;
    }

    if (onSegment != nullptr && !MESegment::isInvalid(onSegment)) {
        const MSLink* link = onSegment->getLink(veh);
        if (link != nullptr) {
            const int status = onSegment->isOpen(veh);
            if (status != MESegment::PROCEED_YES) {
                const MSTrafficLightLogic* tll = link->getTLLogic();
                if (link->haveRed() || link->haveYellow() || (status & MESegment::PROCEED_NO_TLS) != 0) {
                    if (tll != nullptr) {
                        tl = tll->getID();
                        if (tll->getLogicType() == TrafficLightType::RAIL_SIGNAL) {
                            reason = "railSignal";
                            const MSTrafficLightLogic::VehicleVector blockingVehs =
                                const_cast<MSTrafficLightLogic*>(tll)->getBlockingVehicles(link->getTLIndex());
                            if (!blockingVehs.empty()) {
                                blocker = blockingVehs.front()->getID();
                            }
                            return;
                        }
                    }
                    reason = "redLight";
                    return;
                }
                const SUMOTrafficObject* foe = link->getBlockingFoe(
                                                   veh->getEventTime(), veh->getSpeed(), veh->estimateLeaveSpeed(link),
                                                   veh->getVehicleType().getLengthWithGap(), veh->getImpatience(),
                                                   veh->getVehicleType().getCarFollowModel().getMaxDecel(),
                                                   veh->getWaitingTime(), 0., veh, 0.);
                if (foe != nullptr) {
                    reason = foe->isVehicle() ? "minorLink" : "pedestrian";
                    blocker = foe->getID();
                } else {
                    reason = "minorLink";
                }
                return;
            }
        }
    }

    if (toSegment != nullptr && !MESegment::isInvalid(toSegment)) {
        // Downstream segment is full or blocked by headway
        const MEVehicle* tailVeh = nullptr;
        for (int qIdx = 0; qIdx < toSegment->numQueues(); ++qIdx) {
            const std::vector<MEVehicle*>& queue = toSegment->getQueue(qIdx);
            if (!queue.empty()) {
                tailVeh = queue.front();
                break;
            }
        }
        if (tailVeh != nullptr) {
            reason = tailVeh->isStopped() ? "stoppedVehicle" : "queued";
            blocker = tailVeh->getID();
        } else {
            reason = "queued";
        }
    }
}


/****************************************************************************/
