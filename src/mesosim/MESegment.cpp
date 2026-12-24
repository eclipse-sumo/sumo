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
/// @file    MESegment.cpp
/// @author  Daniel Krajzewicz
/// @date    Tue, May 2005
///
// A single mesoscopic segment (cell)
/****************************************************************************/
#include <config.h>

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <limits>
#include <sstream>
#include <utils/common/StdDefs.h>
#include <utils/common/StringTokenizer.h>
#include <utils/common/StringUtils.h>
#include <microsim/MSGlobals.h>
#include <microsim/MSEdge.h>
#include <microsim/MSJunction.h>
#include <microsim/MSNet.h>
#include <microsim/MSLane.h>
#include <microsim/MSLink.h>
#include <microsim/MSMoveReminder.h>
#include <microsim/traffic_lights/MSTrafficLightLogic.h>
#include <microsim/traffic_lights/MSDriveWay.h>
#include <microsim/traffic_lights/MSRailSignalControl.h>
#include <microsim/output/MSXMLRawOut.h>
#include <microsim/output/MSDetectorFileOutput.h>
#include <microsim/MSVehicleControl.h>
#include <microsim/devices/MSDevice.h>
#include <utils/common/FileHelpers.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/common/RandHelper.h>
#include "MEVehicle.h"
#include "MELoop.h"
#include "MESegment.h"

#define DEFAULT_VEH_LENGTH_WITH_GAP (SUMOVTypeParameter::getDefault().length + SUMOVTypeParameter::getDefault().minGap)
// avoid division by zero when driving very slowly
#define MESO_MIN_SPEED (0.05)

//#define DEBUG_OPENED
//#define DEBUG_JAMTHRESHOLD
//#define DEBUG_COND (getID() == "blocker")
//#define DEBUG_COND (true)
#define DEBUG_COND (myEdge.isSelected())
#define DEBUG_COND2(obj) ((obj != 0 && (obj)->isSelected()))


// ===========================================================================
// static member definition
// ===========================================================================
MSEdge MESegment::myDummyParent("MESegmentDummyParent", -1, SumoXMLEdgeFunc::UNKNOWN, "", "", "", -1, 0);
MESegment MESegment::myVaporizationTarget("vaporizationTarget");
SVCPermissions MESegment::myMultiModalWarnings(0);
const double MESegment::DO_NOT_PATCH_JAM_THRESHOLD(std::numeric_limits<double>::max());
const std::string MESegment::OVERRIDE_TLS_PENALTIES("meso.tls.control");


// ===========================================================================
// MESegment::Queue method definitions
// ===========================================================================
MEVehicle*
MESegment::Queue::remove(MEVehicle* v) {
    myOccupancy -= v->getVehicleType().getLengthWithGap();
    assert(std::find(myVehicles.begin(), myVehicles.end(), v) != myVehicles.end());
    if (v == myVehicles.back()) {
        myVehicles.pop_back();
        if (myVehicles.empty()) {
            myOccupancy = 0.;
        } else {
            return myVehicles.back();
        }
    } else {
        myVehicles.erase(std::find(myVehicles.begin(), myVehicles.end(), v));
    }
    return nullptr;
}

void
MESegment::Queue::addDetector(MSMoveReminder* data) {
    myDetectorData.push_back(data);
    for (MEVehicle* const v : myVehicles) {
        v->addReminder(data);
    }
}

void
MESegment::Queue::addReminders(MEVehicle* veh) const {
    for (MSMoveReminder* rem : myDetectorData) {
        veh->addReminder(rem);
    }
}

// ===========================================================================
// MESegment method definitions
// ===========================================================================
MESegment::MESegment(const std::string& id,
                     const MSEdge& parent, MESegment* next,
                     const double length, const double speed,
                     const int idx,
                     const bool multiQueue,
                     const MesoEdgeType& edgeType):
    Named(id), myEdge(parent), myNextSegment(next),
    myLength(length), myIndex(idx),
    myTau_length((double)TIME2STEPS(1) / MAX2(MESO_MIN_SPEED, speed)),
    myNumVehicles(0),
    myLastHeadway(TIME2STEPS(-1)),
    myMeanSpeed(speed),
    myLastMeanSpeedUpdate(SUMOTime_MIN) {

    const std::vector<MSLane*>& lanes = parent.getLanes();
    int usableLanes = 0;
    SVCPermissions maxAllow = 0;
    SVCPermissions minAllow = SVCAll;
    for (MSLane* const l : lanes) {
        const SVCPermissions allow = MSEdge::getMesoPermissions(l->getPermissions());
        if (multiQueue) {
            myQueues.push_back(Queue(allow));
        }
        if (allow != 0) {
            usableLanes++;
            maxAllow |= allow;
            minAllow &= allow;
        }
    }
    if (usableLanes == 0) {
        // cars won't drive here. Give sensible tau values capacity for the ignored classes
        usableLanes = 1;
    }
    if (multiQueue) {
        // vehicles choose their queue by their next edge on the last segment and on all segments ending within the lookahead distance
        const double distToEnd = parent.getLength() - (idx + 1) * length;
        if (next == nullptr || distToEnd < edgeType.lookahead) {
            SearchedMap searched;
            for (const MSEdge* const edge : parent.getSuccessors()) {
                if (edge->isTazConnector()) {
                    continue;
                }
                const std::vector<MSLane*>* const allowed = parent.allowedLanes(*edge);
                assert(allowed != nullptr);
                assert(allowed->size() > 0);
                for (MSLane* const l : *allowed) {
                    std::vector<MSLane*>::const_iterator it = std::find(lanes.begin(), lanes.end(), l);
                    myFollowerMap[edge] |= (1 << distance(lanes.begin(), it));
                }
                if (edgeType.lookahead > 0) {
                    // follow the lanes of this edge into later edges whose turns are within the lookahead distance
                    std::vector<int> reach(lanes.size(), 0);
                    for (int i = 0; i < (int)lanes.size(); i++) {
                        for (const MSLink* const link : lanes[i]->getLinkCont()) {
                            if (&link->getLane()->getEdge() == edge) {
                                reach[i] |= 1 << link->getLane()->getIndex();
                            }
                        }
                    }
                    addDownstreamFollowers(*edge, reach, 0., edgeType.lookahead - MAX2(0., distToEnd), 1, searched);
                }
            }
        }
        myQueueCapacity = length;
    } else {
        myQueues.push_back(Queue(parent.getPermissions()));
        maxAllow &= ~minAllow;
        if ((maxAllow & ~myMultiModalWarnings) != 0) {
            WRITE_WARNINGF("Mismodelled capacity on edge '%'. Not all lanes are usable by vClass '%'. Use option --meso-lane-queue or add unused class to option --meso-ignore-lanes-by-vclass.",
                           myEdge.getID(), getVehicleClassNames(maxAllow & ~myMultiModalWarnings));
            myMultiModalWarnings |= maxAllow;
        }
    }

    initSegment(edgeType, parent, length * usableLanes);
}

void
MESegment::addDownstreamFollowers(const MSEdge& edge, const std::vector<int>& reach, const double dist, const double lookahead, const int depth, SearchedMap& searched) {
    if (dist + edge.getLength() >= lookahead) {
        return;
    }
    // a search with the same reach that started no further away and at least as deep has added everything this one would
    std::vector<std::pair<double, int> >& previous = searched[std::make_pair(&edge, reach)];
    for (const std::pair<double, int>& p : previous) {
        if (p.first <= dist && p.second >= depth) {
            return;
        }
    }
    previous.push_back(std::make_pair(dist, depth));
    const std::vector<MSLane*>& lanes = edge.getLanes();
    int usable = 0;
    for (int i = 0; i < (int)reach.size(); i++) {
        if (reach[i] != 0) {
            usable |= 1 << i;
        }
    }
    for (const MSEdge* const succ : edge.getSuccessors()) {
        if (succ->isTazConnector()) {
            continue;
        }
        // the queues of this segment from which succ can be reached without changing lanes
        int queues = 0;
        std::vector<int> succReach(reach.size(), 0);
        for (int i = 0; i < (int)reach.size(); i++) {
            for (int j = 0; j < (int)lanes.size(); j++) {
                if ((reach[i] & (1 << j)) != 0) {
                    for (const MSLink* const link : lanes[j]->getLinkCont()) {
                        if (&link->getLane()->getEdge() == succ) {
                            queues |= 1 << i;
                            succReach[i] |= 1 << link->getLane()->getIndex();
                        }
                    }
                }
            }
        }
        if (queues != 0) {
            if (queues != usable) {
                myFollowerMap[succ] |= queues;
                myLookahead = MAX2(myLookahead, depth + 1);
            }
            addDownstreamFollowers(*succ, succReach, dist + edge.getLength(), lookahead, depth + 1, searched);
        }
    }
}


void
MESegment::initSegment(const MesoEdgeType& edgeType, const MSEdge& parent, const double capacity) {

    myCapacity = capacity;
    if (myQueues.size() == 1) {
        const double laneScale = capacity / myLength;
        myQueueCapacity = capacity;
        myTau_length = (double)TIME2STEPS(1) / MAX2(MESO_MIN_SPEED, myMeanSpeed) / laneScale;
        // Eissfeldt p. 90 and 151 ff.
        myTau_ff = (SUMOTime)((double)edgeType.tauff / laneScale);
        myTau_fj = (SUMOTime)((double)edgeType.taufj / laneScale);
        myTau_jf = (SUMOTime)((double)edgeType.taujf / laneScale);
        myTau_jj = (SUMOTime)((double)edgeType.taujj / laneScale);
    } else {
        myTau_ff = edgeType.tauff;
        myTau_fj = edgeType.taufj;
        myTau_jf = edgeType.taujf;
        myTau_jj = edgeType.taujj;
    }

    myJunctionControl = myNextSegment == nullptr && (edgeType.junctionControl || MELoop::isEnteringRoundabout(parent));
    updateTLSPenalty(edgeType);

    // only apply to the last segment of an uncontrolled edge that has at least 1 minor link
    myCheckMinorPenalty = (edgeType.minorPenalty > 0 &&
                           myNextSegment == nullptr &&
                           parent.getToJunction()->getType() != SumoXMLNodeType::TRAFFIC_LIGHT &&
                           parent.getToJunction()->getType() != SumoXMLNodeType::TRAFFIC_LIGHT_NOJUNCTION &&
                           parent.getToJunction()->getType() != SumoXMLNodeType::TRAFFIC_LIGHT_RIGHT_ON_RED &&
                           parent.hasMinorLink());
    myMinorPenalty = edgeType.minorPenalty;
    myOvertaking = edgeType.overtaking && myCapacity > myLength;
    // keyed by the edge id because adding or removing edges elsewhere renumbers the numerical ids
    myOvertakeKey = (long long int)((uint64_t)RandHelper::murmur3_32(parent.getID(), myIndex) << 32);

    //std::cout << getID() << " myMinorPenalty=" << myMinorPenalty << " myTLSPenalty=" << myTLSPenalty << " myJunctionControl=" << myJunctionControl << " myOvertaking=" << myOvertaking << "\n";

    recomputeJamThreshold(edgeType.jamThreshold);
}

void
MESegment::updateTLSPenalty(const MesoEdgeType& edgeType, bool overridePenalty) {
    const SumoXMLNodeType junctionType = myEdge.getToJunction()->getType();
    myTLSPenalty = !overridePenalty && (edgeType.tlsPenalty > 0 || edgeType.tlsFlowPenalty > 0)
                   && myNextSegment == nullptr && (junctionType == SumoXMLNodeType::TRAFFIC_LIGHT
                           || junctionType == SumoXMLNodeType::TRAFFIC_LIGHT_NOJUNCTION
                           || junctionType == SumoXMLNodeType::TRAFFIC_LIGHT_RIGHT_ON_RED);
}


MESegment::MESegment(const std::string& id):
    Named(id),
    myEdge(myDummyParent), // arbitrary edge needed to supply the needed reference
    myNextSegment(nullptr), myLength(0), myIndex(0),
    myTau_ff(0), myTau_fj(0), myTau_jf(0), myTau_jj(0),
    myTLSPenalty(false),
    myCheckMinorPenalty(false),
    myMinorPenalty(0),
    myJunctionControl(false),
    myOvertaking(false),
    myTau_length(1) {
}


void
MESegment::updatePermissions() {
    if (myQueues.size() > 1) {
        for (MSLane* lane : myEdge.getLanes()) {
            myQueues[lane->getIndex()].setPermissions(lane->getPermissions());
        }
    } else {
        myQueues.back().setPermissions(myEdge.getPermissions());
    }
}


void
MESegment::recomputeJamThreshold(double jamThresh) {
    if (jamThresh == DO_NOT_PATCH_JAM_THRESHOLD) {
        return;
    }
    if (jamThresh < 0) {
        // compute based on speed
        myJamThreshold = jamThresholdForSpeed(myEdge.getSpeedLimit(), jamThresh);
    } else {
        // compute based on specified percentage
        myJamThreshold = jamThresh * myCapacity;
    }
}


double
MESegment::jamThresholdForSpeed(double speed, double jamThresh) const {
    // vehicles driving freely at maximum speed should not jam
    // we compute how many vehicles could possible enter the segment until the first vehicle leaves
    // and multiply by the space these vehicles would occupy
    // the jamThresh parameter is scale the resulting value
    if (speed == 0) {
        return std::numeric_limits<double>::max();  // never jam. Irrelevant at speed 0 anyway
    }
#ifdef DEBUG_JAMTHRESHOLD
    if (true || DEBUG_COND) {
        std::cout << "jamThresholdForSpeed seg=" << getID() << " speed=" << speed << " jamThresh=" << jamThresh << " ffVehs=" << std::ceil(myLength / (-jamThresh * speed * STEPS2TIME(tauWithVehLength(myTau_ff, DEFAULT_VEH_LENGTH_WITH_GAP)))) << " thresh=" << std::ceil(myLength / (-jamThresh * speed * STEPS2TIME(tauWithVehLength(myTau_ff, DEFAULT_VEH_LENGTH_WITH_GAP)))) * DEFAULT_VEH_LENGTH_WITH_GAP
                  << "\n";
    }
#endif
    return std::ceil(myLength / (-jamThresh * speed * STEPS2TIME(tauWithVehLength(myTau_ff, DEFAULT_VEH_LENGTH_WITH_GAP, 1.)))) * DEFAULT_VEH_LENGTH_WITH_GAP;
}


void
MESegment::addDetector(MSMoveReminder* data, int queueIndex) {
    if (queueIndex == -1) {
        for (Queue& q : myQueues) {
            q.addDetector(data);
        }
    } else {
        assert(queueIndex < (int)myQueues.size());
        myQueues[queueIndex].addDetector(data);
    }
}


/*
void
MESegment::removeDetector(MSMoveReminder* data) {
    std::vector<MSMoveReminder*>::iterator it = std::find(myDetectorData.begin(), myDetectorData.end(), data);
    if (it != myDetectorData.end()) {
        myDetectorData.erase(it);
    }
    for (const Queue& q : myQueues) {
        for (MEVehicle* const v : q.getVehicles()) {
            v->removeReminder(data);
        }
    }
}
*/


void
MESegment::prepareDetectorForWriting(MSMoveReminder& data, int queueIndex) {
    const SUMOTime currentTime = MSNet::getInstance()->getCurrentTimeStep();
    if (queueIndex == -1) {
        for (const Queue& q : myQueues) {
            SUMOTime earliestExitTime = currentTime;
            for (std::vector<MEVehicle*>::const_reverse_iterator i = q.getVehicles().rbegin(); i != q.getVehicles().rend(); ++i) {
                const SUMOTime exitTime = MAX2(earliestExitTime, (*i)->getEventTime());
                (*i)->updateDetectorForWriting(&data, currentTime, exitTime);
                earliestExitTime = exitTime + tauWithVehLength(myTau_ff, (*i)->getVehicleType().getLengthWithGap(), (*i)->getVehicleType().getCarFollowModel().getHeadwayTime());
            }
        }
    } else {
        SUMOTime earliestExitTime = currentTime;
        for (std::vector<MEVehicle*>::const_reverse_iterator i = myQueues[queueIndex].getVehicles().rbegin(); i != myQueues[queueIndex].getVehicles().rend(); ++i) {
            const SUMOTime exitTime = MAX2(earliestExitTime, (*i)->getEventTime());
            (*i)->updateDetectorForWriting(&data, currentTime, exitTime);
            earliestExitTime = exitTime + tauWithVehLength(myTau_ff, (*i)->getVehicleType().getLengthWithGap(), (*i)->getVehicleType().getCarFollowModel().getHeadwayTime());
        }
    }
}


SUMOTime
MESegment::hasSpaceFor(const MEVehicle* const veh, const SUMOTime entryTime, int& qIdx, const bool init) const {
    SUMOTime earliestEntry = SUMOTime_MAX;
    qIdx = 0;
    if (myNumVehicles == 0 && myQueues.size() == 1 && (init || !hasTravelingGaps(0, entryTime))) {
        // we have always space for at least one vehicle
        if (myQueues.front().allows(veh->getVClass())) {
            return entryTime;
        }  else {
            return earliestEntry;
        }
    }
    const SUMOVehicleClass svc = veh->getVClass();
    int minSize = std::numeric_limits<int>::max();
    // the queues leading to the next edges of the vehicle's route
    int usable = -1;
    if (!myFollowerMap.empty()) {
        // the lane chain to a later route edge may run through lanes the vehicle may not use
        int permitted = -1;
        if (myLookahead > 1) {
            permitted = 0;
            for (int i = 0; i < (int)myQueues.size(); i++) {
                if (myQueues[i].allows(svc)) {
                    permitted |= 1 << i;
                }
            }
        }
        const int offset = veh->getEdge() == &myEdge ? 1 : 2;
        for (int k = 0; k < myLookahead; k++) {
            const MSEdge* const succ = veh->succEdge(offset + k);
            if (succ == nullptr) {
                break;
            }
            const auto it = myFollowerMap.find(succ);
            if (it != myFollowerMap.end() && (k == 0 || (usable & it->second & permitted) != 0)) {
                usable &= it->second;
            }
        }
    }
    for (int i = 0; i < (int)myQueues.size(); i++) {
        const Queue& q = myQueues[i];
        const double newOccupancy = q.size() == 0 ? 0. : q.getOccupancy() + veh->getVehicleType().getLengthWithGap();
        if (newOccupancy <= myQueueCapacity) { // we must ensure that occupancy remains below capacity
            if ((usable & (1 << i)) != 0) {
                if (q.allows(svc) && q.size() < minSize) {
                    if (init) {
                        // regular insertions and initial insertions must respect different constraints:
                        if (veh->getInsertionChecks() == (int)InsertionCheck::NONE || hasSpaceForInsertion(q, i, newOccupancy, entryTime)) {
                            qIdx = i;
                            minSize = q.size();
                        }
                    } else if (entryTime >= q.getEntryBlockTime()) {
                        qIdx = i;
                        minSize = q.size();
                    } else {
                        earliestEntry = MIN2(earliestEntry, q.getEntryBlockTime());
                    }
                }
            }
        }
    }
    if (minSize == std::numeric_limits<int>::max()) {
        return earliestEntry;
    }
    return entryTime;
}


bool
MESegment::hasSpaceForInsertion(const Queue& q, int /*qIdx*/, double newOccupancy, SUMOTime /*entryTime*/) const {
    // - regular insertions must respect entryBlockTime
    // - initial insertions should not cause additional jamming
    // - inserted vehicle should be able to continue at the current speed
    if (q.getOccupancy() <= myJamThreshold && !hasBlockedLeader() && !myTLSPenalty) {
        return newOccupancy <= myJamThreshold;
    } else {
        return newOccupancy <= jamThresholdForSpeed(getMeanSpeed(false), -1);
    }
}


bool
MESegment::initialise(MEVehicle* veh, SUMOTime time) {
    int qIdx = 0;
    if (hasSpaceFor(veh, time, qIdx, true) == time) {
        const bool isRail = veh->isRail();
        // see MSLane::isInsertionSuccess
        if (isRail && veh->getInsertionChecks() != (int)InsertionCheck::NONE
                && veh->getParameter().departProcedure != DepartDefinition::SPLIT
                && MSRailSignalControl::isSignalized(veh->getVClass())
                && isRailwayOrShared(myEdge.getPermissions())) {
            const MSDriveWay* dw = MSDriveWay::getDepartureDriveway(veh);
            MSEdgeVector occupied;
            if (dw->foeDriveWayOccupied(false, veh, occupied) || dw->sidingDeadlock(veh)) {
                myEdge.getLanes()[0]->setParameter("insertionBlocked:" + veh->getID(), dw->getID());
                return false;
            }
        }
        receive(veh, qIdx, time, true);
        if (isRail) {
            myEdge.getLanes()[0]->unsetParameter("insertionConstraint:" + veh->getID());
            //unsetParameter("insertionOrder:" + veh->getID());
            //unsetParameter("insertionBlocked:" + veh->getID());
            //// rail_signal (not traffic_light) requires approach information for
            //// switching correctly at the start of the next simulation step
            //if (firstRailSignal != nullptr && firstRailSignal->getJunction()->getType() == SumoXMLNodeType::RAIL_SIGNAL) {
            //    veh->registerInsertionApproach(firstRailSignal, firstRailSignalDist);
            //}
        }
        return true;
    }
    return false;
}


double
MESegment::getMeanSpeed(bool useCached) const {
    const SUMOTime currentTime = MSNet::getInstance()->getCurrentTimeStep();
    if (currentTime != myLastMeanSpeedUpdate || !useCached) {
        myLastMeanSpeedUpdate = currentTime;
        double v = 0;
        int count = 0;
        for (const Queue& q : myQueues) {
            const SUMOTime tau = q.getOccupancy() < myJamThreshold ? myTau_ff : myTau_jf;
            SUMOTime earliestExitTime = currentTime;
            count += q.size();
            for (std::vector<MEVehicle*>::const_reverse_iterator veh = q.getVehicles().rbegin(); veh != q.getVehicles().rend(); ++veh) {
                v += (*veh)->getConservativeSpeed(earliestExitTime); // earliestExitTime is updated!
                earliestExitTime += tauWithVehLength(tau, (*veh)->getVehicleType().getLengthWithGap(), (*veh)->getVehicleType().getCarFollowModel().getHeadwayTime());
            }
        }
        if (count == 0) {
            myMeanSpeed = myEdge.getSpeedLimit();
        } else {
            myMeanSpeed = v / (double) count;
        }
    }
    return myMeanSpeed;
}


void
MESegment::resetCachedSpeeds() {
    myLastMeanSpeedUpdate = SUMOTime_MIN;
}


void
MESegment::updateMesoPositions() const {
    if (myMesoPositionUpdateTime == SIMSTEP) {
        return;
    }
    const double segmentOffset = myStartOffset;
    const double segLength = getLength();
    const double lanesCovered = numQueues() == 1
                                ? std::round(getCapacity() / segLength) : 1.;
    const double now = SIMTIME;
    for (int qIdx = 0; qIdx < numQueues(); ++qIdx) {
        const std::vector<MEVehicle*> queue = getQueue(qIdx);
        const int queueSize = (int)queue.size();
        SUMOTime earliestExitTime = getQueueBlockTime(qIdx);
        int overlap = 0;
        double prevPos = std::numeric_limits<double>::max();
        double lengthAhead = 0.;
        for (int i = 0; i < queueSize; ++i) {
            MEVehicle* const veh = queue[queueSize - i - 1];
            earliestExitTime = MAX2(earliestExitTime, veh->getEventTime());
            const double vehLength = veh->getVehicleType().getLengthWithGap();
            // queued vehicles may have to wait for the start wave (meso-ltm)
            double maxPos = segmentOffset + segLength - getMinDistanceToEnd(qIdx, lengthAhead, SIMSTEP);
            const double oldPos = MAX2(0., veh->getMesoPosition());
            if (i > 0) {
                earliestExitTime += getMinTauWithVehLength(vehLength, veh->getVehicleType().getCarFollowModel().getHeadwayTime());
                maxPos = MIN2(maxPos, prevPos - vehLength / lanesCovered);
            }
            lengthAhead += vehLength;
            const double entry = veh->getLastEntryTimeSeconds();
            assert(STEPS2TIME(earliestExitTime) > entry);
            const double pos = MAX2(MIN2(segmentOffset + segLength * (now - entry) / (STEPS2TIME(earliestExitTime) - entry), maxPos), oldPos);
            if (overlap == 0 && prevPos - pos < vehLength) {
                overlap = lanesCovered > 1. ? -3 : -1;
            } else {
                overlap = 0;
            }
            veh->setMesoPosition(pos, overlap);
            prevPos = pos;
        }
    }
    myMesoPositionUpdateTime = SIMSTEP;
}


void
MESegment::writeVehicles(OutputDevice& of) const {
    for (const Queue& q : myQueues) {
        for (const MEVehicle* const veh : q.getVehicles()) {
            MSXMLRawOut::writeVehicle(of, *veh);
        }
    }
}


MEVehicle*
MESegment::removeCar(MEVehicle* v, SUMOTime leaveTime, const MSMoveReminder::Notification reason) {
    // One could be tempted to do  v->setSegment(next); here but position on lane will be invalid if next == 0
    v->updateDetectors(leaveTime, v->getEventTime(), true, reason);
    if (v->getQueIndex() == PARKING_QUEUE) {
        return nullptr;
    }
    Queue& q = myQueues[v->getQueIndex()];
    myNumVehicles--;
    myEdge.lock();
    MEVehicle* nextLeader = q.remove(v);
    v->invalidateMesoPosition();
    invalidateMesoPositions();
    myEdge.unlock();
    return nextLeader;
}


SUMOTime
MESegment::getNextInsertionTime(SUMOTime earliestEntry) const {
    // since we do not know which queue will be used we give a conservative estimate
    SUMOTime earliestLeave = earliestEntry;
    SUMOTime latestEntry = -1;
    for (const Queue& q : myQueues) {
        earliestLeave = MAX2(earliestLeave, q.getBlockTime());
        latestEntry = MAX2(latestEntry, q.getEntryBlockTime());
    }
    if (myEdge.getSpeedLimit() == 0) {
        return MAX2(earliestEntry, latestEntry);    // FIXME: This line is just an adhoc-fix to avoid division by zero (Leo)
    } else {
        return MAX3(earliestEntry, earliestLeave - TIME2STEPS(myLength / myEdge.getSpeedLimit()), latestEntry);
    }
}


MSLink*
MESegment::findLink(const MEVehicle* veh) const {
    const MSEdge* const nextEdge = veh->succEdge(1);
    if (nextEdge == nullptr || veh->getQueIndex() == PARKING_QUEUE) {
        return nullptr;
    }
    // try to find any link leading to our next edge, start with the lane pointed to by the que index
    const MSLane* const bestLane = myEdge.getLanes()[veh->getQueIndex()];
    for (MSLink* const link : bestLane->getLinkCont()) {
        if (&link->getLane()->getEdge() == nextEdge) {
            return link;
        }
    }
    // this is for the non-multique case, maybe we should use caching here !!!
    for (const MSLane* const lane : myEdge.getLanes()) {
        if (lane != bestLane) {
            for (MSLink* const link : lane->getLinkCont()) {
                if (&link->getLane()->getEdge() == nextEdge) {
                    return link;
                }
            }
        }
    }
    return nullptr;
}


int
MESegment::isOpen(const MEVehicle* veh) const {
#ifdef DEBUG_OPENED
    if (DEBUG_COND || DEBUG_COND2(veh)) {
        gDebugFlag1 = true;
        std::cout << SIMTIME << " opened seg=" << getID() << " veh=" << Named::getIDSecure(veh)
                  << " tlsPenalty=" << myTLSPenalty;
        const MSLink* link = getLink(veh);
        if (link == 0) {
            std::cout << " link=0";
        } else {
            std::cout << " prio=" << link->havePriority()
                      << " override=" << limitedControlOverride(link)
                      << " isOpen=" << link->opened(veh->getEventTime(), veh->getSpeed(), veh->estimateLeaveSpeed(link),
                                                    veh->getVehicleType().getLengthWithGap(), veh->getImpatience(),
                                                    veh->getVehicleType().getCarFollowModel().getMaxDecel(), veh->getWaitingTime(),
                                                    0, nullptr, false, veh)
                      << " et=" << veh->getEventTime()
                      << " v=" << veh->getSpeed()
                      << " vLeave=" << veh->estimateLeaveSpeed(link)
                      << " impatience=" << veh->getImpatience()
                      << " tWait=" << veh->getWaitingTime();
        }
        std::cout << "\n";
        gDebugFlag1 = false;
    }
#endif
    if (myTLSPenalty) {
        // XXX should limited control take precedence over tls penalty?
        return PROCEED_YES;
    }
    const MSLink* link = getLink(veh);
    bool open = (link == nullptr
            || link->havePriority()
            || limitedControlOverride(link)
            || link->opened(veh->getEventTime(), veh->getSpeed(), veh->estimateLeaveSpeed(link),
                veh->getVehicleType().getLengthWithGap(), veh->getImpatience(),
                veh->getVehicleType().getCarFollowModel().getMaxDecel(), veh->getWaitingTime(),
                0, nullptr, false, veh));
    if (open && link != nullptr && !link->havePriority() && !limitedControlOverride(link)
            && !(link->isCont() && MSGlobals::gUsingInternalLanes)
            && !(veh->getImpatience() == 1 && !link->getLane()->getEdge().isRoundabout())) {
        const SUMOTime clearTime = getFoeBlockTime(link, veh);
        if (clearTime > veh->getEventTime()) {
            if (veh->getEventTime() <= SIMSTEP) {
                const_cast<MEVehicle*>(veh)->setFoeBlockTime(clearTime);
            }
            open = false;
        }
    }
    if (open) {
        return PROCEED_YES;
    } else {
        int status = PROCEED_NO;
        if (link != nullptr && link->isTLSControlled()) {
            status |= PROCEED_NO_TLS;
        }
        return status;
    }
}


bool
MESegment::limitedControlOverride(const MSLink* link) const {
    assert(link != nullptr);
    if (!MSGlobals::gMesoLimitedJunctionControl) {
        return false;
    }
    // if the target segment of this link is not saturated junction control is disabled
    const MSEdge& targetEdge = link->getLane()->getEdge();
    const MESegment* target = MSGlobals::gMesoNet->getSegmentForEdge(targetEdge);
    return (target->getBruttoOccupancy() * 2 < target->myJamThreshold) && !targetEdge.isRoundabout();
}


SUMOTime
MESegment::getFoeBlockTime(const MSLink* link, const MEVehicle* veh) const {
    const auto& vTypeParams = veh->getVehicleType().getParameter();
    const double ignoreJunctionProb = vTypeParams.getJMParam(SUMO_ATTR_JM_IGNORE_JUNCTION_FOE_PROB, 0);
    const double ignoreFoeProb = vTypeParams.getJMParam(SUMO_ATTR_JM_IGNORE_FOE_PROB, 0);
    const double ignoreFoeSpeed = vTypeParams.getJMParam(SUMO_ATTR_JM_IGNORE_FOE_SPEED, 0);
    const bool hasJMParams = veh->getParameter().wasSet(VEHPARS_JUNCTIONMODEL_PARAMS_SET);
    std::vector<std::string> ignoreTypes;
    std::vector<std::string> ignoreIDs;
    if (hasJMParams) {
        ignoreTypes = StringTokenizer(veh->getParameter().getParameter(toString(SUMO_ATTR_JM_IGNORE_TYPES), "")).getVector();
        ignoreIDs = StringTokenizer(veh->getParameter().getParameter(toString(SUMO_ATTR_JM_IGNORE_IDS), "")).getVector();
    }
    SUMOTime result = SUMOTime_MIN;
    const SUMOTime eventTime = veh->getEventTime();
    const auto checkFoeLink = [&](const MSLink* const foeLink) {
        if (foeLink->haveRed()) {
            return;
        }
        const MSLane* const laneBefore = foeLink->getLaneBefore();
        if (laneBefore == nullptr) {
            return;
        }
        const MESegment* foeSeg = MSGlobals::gMesoNet->getSegmentForEdge(laneBefore->getEdge());
        while (foeSeg != nullptr && foeSeg->getNextSegment() != nullptr) {
            foeSeg = foeSeg->getNextSegment();
        }
        if (foeSeg == nullptr) {
            return;
        }
        const auto it = foeSeg->myLinkBlockTimes.find(foeLink);
        if (it == foeSeg->myLinkBlockTimes.end()) {
            return;
        }
        const FoeBlockInfo& fbi = it->second;
        if (eventTime < fbi.entryTime || eventTime >= fbi.clearTime || fbi.vehID == veh->getID()) {
            return;
        }
        if (hasJMParams && (std::find(ignoreTypes.begin(), ignoreTypes.end(), fbi.vTypeID) != ignoreTypes.end()
                            || std::find(ignoreIDs.begin(), ignoreIDs.end(), fbi.vehID) != ignoreIDs.end())) {
            return;
        }
        if (ignoreJunctionProb > 0 && ignoreJunctionProb >= RandHelper::rand(veh->getRNG())) {
            return;
        }
        if (ignoreFoeProb > 0 && ignoreFoeSpeed >= fbi.speed && ignoreFoeProb >= RandHelper::rand(veh->getRNG())) {
            return;
        }
        result = MAX2(result, fbi.clearTime);
    };
    if (link->getTLLogic() != nullptr && link->getOffState() == LINKSTATE_ALLWAY_STOP
            && link->getCorrespondingEntryLink()->getState() == LINKSTATE_ALLWAY_STOP && link->isEntryLink()) {
        for (const MSLane* const foeLane : link->getCorrespondingExitLink()->getFoeLanes()) {
            if (!foeLane->getIncomingLanes().empty()) {
                const MSLink* const viaLink = foeLane->getIncomingLanes().front().viaLink;
                if (viaLink->getLaneBefore()->isNormal()) {
                    checkFoeLink(viaLink);
                }
            }
        }
    } else {
        for (const MSLink* const foeLink : link->getFoeLinks()) {
            checkFoeLink(foeLink);
        }
    }
    return result;
}


SUMOTime
MESegment::computeHeadway(Queue& /*q*/, const Queue& qNext, const MESegment* const next, const MEVehicle* veh) const {
    const bool nextFree = qNext.getOccupancy() <= next->myJamThreshold;
    const SUMOTime tau = (!veh->wasJammed()
                          ? (nextFree ? myTau_ff : myTau_fj)
                          : (nextFree ? myTau_jf : getTauJJ((double)qNext.size(), next->myQueueCapacity, next->myJamThreshold)));
    assert(tau >= 0);
    SUMOTime headway = tauWithVehLength(tau, veh->getVehicleType().getLengthWithGap(), veh->getVehicleType().getCarFollowModel().getHeadwayTime());
    if (myTLSPenalty) {
        const MSLink* const tllink = getLink(veh, true);
        if (tllink != nullptr && tllink->isTLSControlled()) {
            assert(tllink->getGreenFraction() > 0);
            headway = (SUMOTime)((double)headway / tllink->getGreenFraction());
        }
    }
    return headway;
}


void
MESegment::send(MEVehicle* veh, MESegment* const next, const int nextQIdx, SUMOTime time, const MSMoveReminder::Notification reason) {
    Queue& q = myQueues[veh->getQueIndex()];
    assert(isInvalid(next) || time >= q.getBlockTime());
    MSLink* const link = getLink(veh);
    if (link != nullptr) {
        if (!isInvalid(next) && next->getIndex() == 0 && &next->getEdge() == &link->getViaLaneOrLane()->getEdge()) {
            const MSLink::ApproachingVehicleInformation* const avi = link->getApproachingPtr(veh);
            const SUMOTime arrivalTime = avi != nullptr ? avi->arrivalTime : time;
            const SUMOTime leaveTime = avi != nullptr ? avi->leavingTime : link->getLeaveTime(
                                           time, veh->getSpeed(), link->getViaLaneOrLane()->getVehicleMaxSpeed(veh),
                                           veh->getVehicleType().getLength());
            const SUMOTime clearTime = arrivalTime + (leaveTime - arrivalTime) / 2;
            FoeBlockInfo& fbi = myLinkBlockTimes[link];
            if (clearTime > time && (fbi.entryTime > time || clearTime >= fbi.clearTime)) {
                fbi.entryTime = time;
                fbi.clearTime = clearTime;
                fbi.vehID = veh->getID();
                fbi.vTypeID = veh->getVehicleType().getID();
                fbi.speed = avi != nullptr ? avi->speed : veh->getSpeed();
            }
        }
        link->removeApproaching(veh);
    }
    if (veh->isStopped()) {
        veh->processStop();
    }
    MEVehicle* lc = removeCar(veh, time, reason); // new leaderCar
    q.setBlockTime(time);
    if (myEdge.isNormal() && myCapacity >= 22.5) {
        veh->markJammed(q.getOccupancy() > myJamThreshold);
    }
    if (!isInvalid(next)) {
        myLastHeadway = computeHeadway(q, next->myQueues[nextQIdx], next, veh);
        q.setBlockTime(time + myLastHeadway);
    }
    if (lc != nullptr) {
        lc->setEventTime(MAX2(lc->getEventTime(), q.getBlockTime()));
        MSGlobals::gMesoNet->addLeaderCar(lc, getLink(lc));
    }
}


SUMOTime
MESegment::getTauJJ(double nextQueueSize, double nextQueueCapacity, double nextJamThreshold) const {
    // compute coefficients for the jam-jam headway function
    // this function models the effect that "empty space" needs to move
    // backwards through the downstream segment before the upstream segment may
    // send annother vehicle.
    // this allows jams to clear and move upstream.
    // the headway function f(x) depends on the number of vehicles in the
    // downstream segment x
    // f is a linear function that passes through the following fixed points:
    // f(n_jam_threshold) = tau_jf_withLength (for continuity)
    // f(headwayCapacity) = myTau_jj * headwayCapacity

    const SUMOTime tau_jf_withLength = tauWithVehLength(myTau_jf, DEFAULT_VEH_LENGTH_WITH_GAP, 1.);
    // number of vehicles that fit into the NEXT queue (could be larger than expected with DEFAULT_VEH_LENGTH_WITH_GAP!)
    const double headwayCapacity = MAX2(nextQueueSize, nextQueueCapacity / DEFAULT_VEH_LENGTH_WITH_GAP);
    // number of vehicles above which the NEXT queue is jammed
    const double n_jam_threshold = headwayCapacity * nextJamThreshold / nextQueueCapacity;

    // slope a and axis offset b for the jam-jam headway function
    // solving f(x) = a * x + b
    const double a = (STEPS2TIME(myTau_jj) * headwayCapacity - STEPS2TIME(tau_jf_withLength)) / (headwayCapacity - n_jam_threshold);
    const double b = headwayCapacity * (STEPS2TIME(myTau_jj) - a);

    // it is only well defined for nextQueueSize >= n_jam_threshold (which may not be the case for longer vehicles), so we take the MAX
    return TIME2STEPS(a * MAX2(nextQueueSize, n_jam_threshold) + b);
}


bool
MESegment::overtake(const MEVehicle* veh) const {
    // the global RNG would let the number of draws elsewhere decide this vehicle's outcome
    const long long int key = veh->getRandomSeed() ^ myOvertakeKey;
    return myOvertaking && RandHelper::randHash(key) > (getBruttoOccupancy() / myCapacity);
}


void
MESegment::addReminders(MEVehicle* veh) const {
    if (veh->getQueIndex() != PARKING_QUEUE) {
        myQueues[veh->getQueIndex()].addReminders(veh);
    }
}


double
MESegment::getVehicleMaxSpeed(const MEVehicle& veh, int queueIndex) const {
    const auto& routeLanes = veh.getEdge()->getLanes();
    // The route edge is still the incoming edge until the vehicle leaves the junction.
    const MSLane* const lane = queueIndex < (int)routeLanes.size()
            ? routeLanes[queueIndex] : myEdge.getLanes()[queueIndex];
    return lane->getVehicleMaxSpeed(&veh);
}


void
MESegment::receive(MEVehicle* veh, const int qIdx, SUMOTime time, const bool isDepart, const bool isTeleport, const bool newEdge) {
    const double speed = isDepart ? -1 : MAX2(veh->getSpeed(), MESO_MIN_SPEED); // on the previous segment
    veh->setSegment(this); // for arrival checking
    veh->setLastEntryTime(time);
    veh->setBlockTime(SUMOTime_MAX);
    if (!isDepart && (
                // arrival on entering a new edge
                (newEdge && myEdge.isNormal() && veh->moveRoutePointer())
                // arrival on entering a new segment
                || veh->hasArrived())) {
        // route has ended
        veh->setEventTime(time + TIME2STEPS(myLength / speed)); // for correct arrival speed
        addReminders(veh);
        veh->activateReminders(MSMoveReminder::NOTIFICATION_JUNCTION);
        veh->updateDetectors(time, veh->getEventTime(), true,
                             veh->getEdge()->isVaporizing() ? MSMoveReminder::NOTIFICATION_VAPORIZED_VAPORIZER : MSMoveReminder::NOTIFICATION_ARRIVED);
        MSNet::getInstance()->getVehicleControl().scheduleVehicleRemoval(veh);
        return;
    }
    assert(veh->getEdge() == &getEdge() || getEdge().isInternal());
    // route continues
    Queue& q = myQueues[qIdx];
    const double maxSpeedOnEdge = getVehicleMaxSpeed(*veh, qIdx);
    const double uspeed = MAX2(maxSpeedOnEdge, MESO_MIN_SPEED);
    std::vector<MEVehicle*>& cars = q.getModifiableVehicles();
    MEVehicle* newLeader = nullptr; // first vehicle in the current queue
    const SUMOTime stopTime = veh->checkStop(time);
    SUMOTime tleave = MAX2(stopTime + TIME2STEPS(myLength / uspeed) + getLinkPenalty(veh), q.getBlockTime());
    if (veh->isStopped()) {
        myEdge.addWaiting(veh);
    }
    if (veh->isParking()) {
        // parking stops should take at least 1ms
        veh->setEventTime(MAX2(stopTime, veh->getEventTime() + 1));
        veh->setSegment(this, PARKING_QUEUE);
        myEdge.getLanes()[0]->addParking(veh);  // TODO for GUI only
    } else {
        myEdge.lock();
        if (cars.empty()) {
            cars.push_back(veh);
            newLeader = veh;
        } else {
            SUMOTime leaderOut = cars[0]->getEventTime();
            if (!isDepart && leaderOut > tleave && overtake(veh)) {
                if (cars.size() == 1) {
                    // the overtaken car is no longer the leader and must not block foes
                    MSLink* const link = getLink(cars[0]);
                    if (link != nullptr) {
                        link->removeApproaching(cars[0]);
                    }
                    MSGlobals::gMesoNet->removeLeaderCar(cars[0]);
                    newLeader = veh;
                }
                cars.insert(cars.begin() + 1, veh);
            } else {
                tleave = MAX2(leaderOut + tauWithVehLength(myTau_ff, cars[0]->getVehicleType().getLengthWithGap(), cars[0]->getVehicleType().getCarFollowModel().getHeadwayTime()), tleave);
                cars.insert(cars.begin(), veh);
            }
        }
        invalidateMesoPositions();
        myEdge.unlock();
        myNumVehicles++;
        if (!isDepart && !isTeleport) {
            // departs and teleports could take place anywhere on the edge so they should not block regular flow
            // the -1 facilitates interleaving of multiple streams
            q.setEntryBlockTime(time + tauWithVehLength(myTau_ff, veh->getVehicleType().getLengthWithGap(), veh->getVehicleType().getCarFollowModel().getHeadwayTime()) - 1);
        }
        q.setOccupancy(MIN2(myQueueCapacity, q.getOccupancy() + veh->getVehicleType().getLengthWithGap()));
        veh->setEventTime(tleave);
        veh->setUnqueuedEventTime(tleave);
        veh->setSegment(this, qIdx);
    }
    addReminders(veh);
    if (isDepart) {
        veh->onDepart();
        veh->activateReminders(MSMoveReminder::NOTIFICATION_DEPARTED);
    } else if (newEdge) {
        veh->activateReminders(MSMoveReminder::NOTIFICATION_JUNCTION);
    } else {
        veh->activateReminders(MSMoveReminder::NOTIFICATION_SEGMENT);
    }
    if (veh->isParking()) {
        MSGlobals::gMesoNet->addLeaderCar(veh, nullptr);
    } else {
        if (newLeader != nullptr) {
            MSGlobals::gMesoNet->addLeaderCar(newLeader, getLink(newLeader));
        }
    }
}


bool
MESegment::vaporizeAnyCar(SUMOTime currentTime, const MSDetectorFileOutput* filter) {
    for (const Queue& q : myQueues) {
        if (q.size() > 0) {
            for (MEVehicle* const veh : q.getVehicles()) {
                if (filter->vehicleApplies(*veh)) {
                    MSGlobals::gMesoNet->removeLeaderCar(veh);
                    MSGlobals::gMesoNet->changeSegment(veh, currentTime + 1, &myVaporizationTarget, MSMoveReminder::NOTIFICATION_VAPORIZED_CALIBRATOR);
                    return true;
                }
            }
        }
    }
    return false;
}


void
MESegment::setSpeedForQueue(double newSpeed, SUMOTime currentTime, SUMOTime blockTime, const std::vector<MEVehicle*>& vehs) {
    MEVehicle* v = vehs.back();
    SUMOTime oldEarliestExitTime = currentTime;
    const SUMOTime oldExit = MAX2(oldEarliestExitTime, v->getEventTime());
    v->updateDetectors(currentTime, oldExit, false);
    oldEarliestExitTime = oldExit + tauWithVehLength(myTau_ff, v->getVehicleType().getLengthWithGap(), v->getVehicleType().getCarFollowModel().getHeadwayTime());
    SUMOTime newEvent = MAX2(newArrival(v, newSpeed, currentTime), blockTime);
    if (v->getEventTime() != newEvent) {
        MSGlobals::gMesoNet->removeLeaderCar(v);
        v->setEventTime(newEvent);
        MSGlobals::gMesoNet->addLeaderCar(v, getLink(v));
    }
    for (std::vector<MEVehicle*>::const_reverse_iterator i = vehs.rbegin() + 1; i != vehs.rend(); ++i) {
        const SUMOTime oldExitTime = MAX2(oldEarliestExitTime, (*i)->getEventTime());
        (*i)->updateDetectors(currentTime, oldExitTime, false);
        const SUMOTime minTau = tauWithVehLength(myTau_ff, (*i)->getVehicleType().getLengthWithGap(), (*i)->getVehicleType().getCarFollowModel().getHeadwayTime());
        oldEarliestExitTime = oldExitTime + minTau;
        newEvent = MAX2(newArrival(*i, newSpeed, currentTime), newEvent + minTau);
        (*i)->setEventTime(newEvent);
    }
}


SUMOTime
MESegment::newArrival(const MEVehicle* const v, double newSpeed, SUMOTime currentTime) {
    // since speed is only an upper bound, pos may be too optimistic
    const double pos = MIN2(myLength, STEPS2TIME(currentTime - v->getLastEntryTime()) * v->getSpeed());
    // traveltime may not be 0
    double tt = (myLength - pos) / MAX2(newSpeed, MESO_MIN_SPEED);
    return currentTime + MAX2(TIME2STEPS(tt), SUMOTime(1));
}


void
MESegment::setSpeed(double newSpeed, SUMOTime currentTime, double jamThresh, int qIdx) {
    recomputeJamThreshold(jamThresh);
    //myTau_length = MAX2(MESO_MIN_SPEED, newSpeed) * myEdge.getLanes().size() / TIME2STEPS(1);
    int i = 0;
    for (const Queue& q : myQueues) {
        if (q.size() != 0) {
            if (qIdx == -1 || qIdx == i) {
                setSpeedForQueue(newSpeed, currentTime, q.getBlockTime(), q.getVehicles());
            }
        }
        i++;
    }
}


SUMOTime
MESegment::getEventTime() const {
    SUMOTime result = SUMOTime_MAX;
    for (const Queue& q : myQueues) {
        if (q.size() != 0 && q.getVehicles().back()->getEventTime() < result) {
            result = q.getVehicles().back()->getEventTime();
        }
    }
    if (result < SUMOTime_MAX) {
        return result;
    }
    return -1;
}


void
MESegment::saveState(OutputDevice& out) const {
    std::string linkState;
    if (!myLinkBlockTimes.empty()) {
        std::ostringstream states;
        states << std::setprecision(std::numeric_limits<double>::max_digits10);
        for (const MSLane* lane : myEdge.getLanes()) {
            for (const MSLink* link : lane->getLinkCont()) {
                const auto block = myLinkBlockTimes.find(link);
                if (block == myLinkBlockTimes.end() || block->second.clearTime <= SIMSTEP - DELTA_T) {
                    continue;
                }
                const FoeBlockInfo& info = block->second;
                states << lane->getID() << ' ' << link->getViaLaneOrLane()->getID() << ' '
                       << info.entryTime << ' ' << info.clearTime << ' ' << info.vehID << ' '
                       << info.vTypeID << ' ' << info.speed << ' ';
            }
        }
        linkState = states.str();
    }
    bool write = !linkState.empty();
    for (int i = 0; i < (int)myQueues.size(); i++) {
        if (myQueues[i].getBlockTime() != -1 || !myQueues[i].getVehicles().empty() || getQueueExtraState(i) != "") {
            write = true;
            break;
        }
    }
    if (write) {
        out.openTag(SUMO_TAG_SEGMENT).writeAttr(SUMO_ATTR_ID, getID());
        if (!linkState.empty()) {
            out.writeAttr(SUMO_ATTR_STATE, linkState, false, true);
        }
        for (int i = 0; i < (int)myQueues.size(); i++) {
            const Queue& q = myQueues[i];
            out.openTag(SUMO_TAG_VIEWSETTINGS_VEHICLES);
            out.writeAttr(SUMO_ATTR_TIME, toString<SUMOTime>(q.getBlockTime()));
            out.writeAttr(SUMO_ATTR_BLOCKTIME, toString<SUMOTime>(q.getEntryBlockTime()));
            out.writeAttr(SUMO_ATTR_VALUE, q.getVehicles());
            const std::string extra = getQueueExtraState(i);
            if (extra != "") {
                out.writeAttr(SUMO_ATTR_STATE, extra);
            }
            out.closeTag();
        }
        out.closeTag();
    }
}


void
MESegment::clearState() {
    invalidateMesoPositions();
    myLinkBlockTimes.clear();
    for (Queue& q : myQueues) {
        for (MEVehicle* veh : q.getModifiableVehicles()) {
            veh->invalidateMesoPosition();
        }
        q.getModifiableVehicles().clear();
    }
}

void
MESegment::loadLinkBlockState(const std::string& state, SUMOTime offset) {
    const std::vector<std::string> entries = StringTokenizer(state).getVector();
    const size_t fields = 7;
    if (entries.size() % fields != 0) {
        throw ProcessError(TLF("Invalid junction clearance state for segment '%'.", getID()));
    }
    for (size_t i = 0; i < entries.size(); i += fields) {
        const MSLane* from = MSLane::dictionary(entries[i]);
        if (from == nullptr || &from->getEdge() != &myEdge) {
            throw ProcessError(TLF("Unknown lane '%' in junction clearance state for segment '%'.", entries[i], getID()));
        }
        const auto& links = from->getLinkCont();
        const auto link = std::find_if(links.begin(), links.end(), [&](const MSLink* candidateLink) {
            return candidateLink->getViaLaneOrLane()->getID() == entries[i + 1];
        });
        if (link == links.end()) {
            throw ProcessError(TLF("Unknown link to lane '%' in junction clearance state for segment '%'.", entries[i + 1], getID()));
        }
        myLinkBlockTimes[*link] = {StringUtils::toLong(entries[i + 2]) - offset,
                                 StringUtils::toLong(entries[i + 3]) - offset,
                                 entries[i + 4], entries[i + 5], StringUtils::toDouble(entries[i + 6])};
    }
}


void
MESegment::loadState(const std::vector<SUMOVehicle*>& vehs, const SUMOTime blockTime, const SUMOTime entryBlockTime, const int queIdx) {
    invalidateMesoPositions();
    Queue& q = myQueues[queIdx];
    for (SUMOVehicle* veh : vehs) {
        MEVehicle* v = static_cast<MEVehicle*>(veh);
        assert(v->getSegment() == this || myEdge.isInternal());
        if (myEdge.isInternal()) {
            v->setSegment(this, v->getQueIndex());
        }
        q.getModifiableVehicles().push_back(v);
        myNumVehicles++;
        q.setOccupancy(q.getOccupancy() + v->getVehicleType().getLengthWithGap());
        addReminders(v);
    }
    if (q.size() != 0) {
        // add the last vehicle of this queue
        // !!! one question - what about the previously added vehicle? Is it stored twice?
        MEVehicle* veh = q.getVehicles().back();
        MSGlobals::gMesoNet->addLeaderCar(veh, getLink(veh), true);
    }
    q.setBlockTime(blockTime);
    q.setEntryBlockTime(entryBlockTime);
    q.setOccupancy(MIN2(q.getOccupancy(), myQueueCapacity));
}


std::vector<const MEVehicle*>
MESegment::getVehicles() const {
    std::vector<const MEVehicle*> result;
    for (const Queue& q : myQueues) {
        result.insert(result.end(), q.getVehicles().begin(), q.getVehicles().end());
    }
    return result;
}


bool
MESegment::hasBlockedLeader() const {
    for (const Queue& q : myQueues) {
        if (q.size() > 0 && q.getVehicles().back()->getWaitingTime() > 0) {
            return true;
        }
    }
    return false;
}


double
MESegment::getFlow() const {
    return 3600 * getCarNumber() * getMeanSpeed() / myLength;
}


SUMOTime
MESegment::getLinkPenalty(const MEVehicle* veh) const {
    const MSLink* link = getLink(veh, myTLSPenalty || myCheckMinorPenalty);
    if (link != nullptr) {
        SUMOTime result = 0;
        if (link->isTLSControlled() && myTLSPenalty) {
            result += link->getMesoTLSPenalty();
        }
        // minor tls links may get an additional penalty
        if (!link->havePriority() &&
                // do not apply penalty on top of tLSPenalty
                !myTLSPenalty &&
                // do not apply penalty if limited control is active
                (!MSGlobals::gMesoLimitedJunctionControl || limitedControlOverride(link))) {
            result += myMinorPenalty;
        }
        return result;
    } else {
        return 0;
    }
}


double
MESegment::getWaitingSeconds() const {
    double result = 0;
    for (const Queue& q : myQueues) {
        // @note: only the leader currently accumulates waitingTime but this might change in the future
        for (const MEVehicle* veh : q.getVehicles()) {
            result += veh->getWaitingSeconds();
        }
    }
    return result;
}


/****************************************************************************/
