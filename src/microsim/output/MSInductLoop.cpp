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
/// @file    MSInductLoop.cpp
/// @author  Christian Roessel
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @author  Sascha Krieg
/// @author  Michael Behrisch
/// @author  Laura Bieker
/// @author  Mirko Barthauer
/// @date    2004-11-23
///
// An unextended detector measuring at a fixed position on a fixed lane.
/****************************************************************************/
#include <config.h>

#include "MSInductLoop.h"
#include <algorithm>
#include <cassert>
#include <numeric>
#include <utility>
#ifdef HAVE_FOX
#include <utils/common/ScopedLocker.h>
#endif
#include <utils/common/WrappingCommand.h>
#include <utils/common/ToString.h>
#include <microsim/MSEventControl.h>
#include <microsim/MSLane.h>
#include <microsim/MSEdge.h>
#include <microsim/MSVehicle.h>
#include <microsim/MSNet.h>
#include <microsim/MSVehicleControl.h>
#include <microsim/transportables/MSTransportable.h>
#include <microsim/transportables/MSPModel.h>
#include <mesosim/MELoop.h>
#include <mesosim/MESegment.h>
#include <mesosim/MEVehicle.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/UtilExceptions.h>
#include <utils/common/StringUtils.h>
#include <utils/common/StringTokenizer.h>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/xml/SUMOSAXAttributes.h>

#define HAS_NOT_LEFT_DETECTOR -1

//#define DEBUG_E1_NOTIFY_MOVE

#define DEBUG_COND (true)
//#define DEBUG_COND (isSelected())
//#define DEBUG_COND (getID()=="")

// ===========================================================================
// method definitions
// ===========================================================================
MSInductLoop::MSInductLoop(const std::string& id, MSLane* const lane,
                           double positionInMeters,
                           double length, std::string name,
                           const std::string& vTypes,
                           const std::string& nextEdges,
                           int detectPersons,
                           const bool needLocking) :
    MSMoveReminder(id, lane),
    MSDetectorFileOutput(id, vTypes, nextEdges, detectPersons),
    myName(name),
    myPosition(positionInMeters),
    myEndPosition(myPosition + length),
    myNeedLock(needLocking || MSGlobals::gNumSimThreads > 1),
    // initialize in a way which doesn't impact actualted traffic lights at simulation start (yet doesn't look ugly in the outputs)
    myLastLeaveTime(-3600),
    myOverrideTime(-1),
    myOverrideEntryTime(-1),
    myVehicleDataCont(),
    myVehiclesOnDet(),
    myLastIntervalEnd(-1),
    mySegment(nullptr) {
    assert(length >= 0);
    assert(myPosition >= 0 && myEndPosition <= myLane->getLength());
    reset();
    if (MSGlobals::gUseMesoSim) {
        // used by actuated tls
        mySegment = MSGlobals::gMesoNet->getSegmentForEdge(lane->getEdge(), myPosition);
        mySegment->addDetector(this);
        mySegmentPos = myPosition - mySegment->getIndex() * mySegment->getLength();
    }
}


MSInductLoop::~MSInductLoop() {
}


void
MSInductLoop::reset() {
#ifdef HAVE_FOX
    ScopedLocker<> lock(myNotificationMutex, myNeedLock);
#endif
    myEnteredVehicleNumber = 0;
    myLastVehicleDataCont = myVehicleDataCont;
    myVehicleDataCont.clear();
    myLastIntervalBegin = myLastIntervalEnd;
    myLastIntervalEnd = SIMSTEP;
}


bool
MSInductLoop::notifyEnter(SUMOTrafficObject& veh, Notification reason, const MSLane* /* enteredLane */) {
    // vehicles must be kept if the "inductionloop" wants to detect passeengers
    if (!vehicleApplies(veh) && (veh.isPerson() || myDetectPersons <= (int)PersonMode::WALK)) {
        return false;
    }
    if (MSGlobals::gUseMesoSim) {
        MEVehicle* mesoveh = dynamic_cast<MEVehicle*>(&veh);
        assert(mesoveh != nullptr);
        const MESegment* seg = mesoveh->getSegment();
        if (MSGlobals::gMesoInterpolatePos) {
            if (seg != nullptr && seg == mySegment && mesoveh->getQueIndex() >= 0
                    && (seg->numQueues() == 1 || mesoveh->getQueIndex() == myLane->getIndex())) {
                myMesoPositionSamples.emplace(mesoveh, MesoPositionSample{
                    myPosition - mySegmentPos, mesoveh->getLastEntryTimeSeconds()
                });
                return true;
            }
            return false;
        }
        if (seg != nullptr && (seg->numQueues() == 1 || mesoveh->getQueIndex() == myLane->getIndex())) {
            const SUMOTime onSegTime = mesoveh->getEventTime() - mesoveh->getLastEntryTime();
            // extrapolate movement
            const SUMOTime exLeaveTime = mesoveh->getLastEntryTime() + (SUMOTime)((double)onSegTime * mySegmentPos / seg->getLength());
            //std::cout << SIMTIME << " det=" << getID() << " veh=" << veh.getID() << " entry=" << STEPS2TIME(mesoveh->getLastEntryTime()) << " et=" << STEPS2TIME(mesoveh->getEventTime()) << " exLeaveTime=" << STEPS2TIME(exLeaveTime) << "\n";
            myNextMesoLeaveTimes.push(exLeaveTime);
        }
        return true;
    }
    if (reason != NOTIFICATION_JUNCTION) { // the junction case is handled in notifyMove
        if (veh.getBackPositionOnLane(myLane) >= myPosition) {
            return false;
        }
        if (veh.getPositionOnLane() >= myPosition) {
#ifdef HAVE_FOX
            ScopedLocker<> lock(myNotificationMutex, myNeedLock);
#endif
            myVehiclesOnDet[&veh] = SIMTIME;
            myEnteredVehicleNumber++;
            // A vehicle inserted on the detector has no measured front entry.
            myLastRearExitTime = INVALID_DOUBLE;
            myLastFrontEntryTime = INVALID_DOUBLE;
        }
    }
    return true;
}


bool
MSInductLoop::notifyMove(SUMOTrafficObject& veh, double oldPos,
                         double newPos, double newSpeed) {
    if (newPos < myPosition) {
        // detector not reached yet
        return true;
    }
    if (myDetectPersons > (int)PersonMode::WALK && !veh.isPerson()) {
        bool keep = false;
        MSBaseVehicle& v = dynamic_cast<MSBaseVehicle&>(veh);
        for (MSTransportable* p : v.getPersons()) {
            keep = notifyMove(*p, oldPos, newPos, newSpeed);
        }
        return keep;
    }
#ifdef HAVE_FOX
    ScopedLocker<> lock(myNotificationMutex, myNeedLock);
#endif
    const double oldSpeed = veh.getPreviousSpeed();
    if (newPos >= myPosition && oldPos < myPosition) {
        // entered the detector by move
        const double timeBeforeEnter = MSCFModel::passingTime(oldPos, myPosition, newPos, oldSpeed, newSpeed);
        const double entryTime = SIMTIME + timeBeforeEnter;
        if (myLastFrontEntryTime == INVALID_DOUBLE || entryTime > myLastFrontEntryTime) {
            myLastFrontEntryTime = entryTime;
            myPreviousRearExitTime = myLastRearExitTime;
        } else if (entryTime == myLastFrontEntryTime) {
            // simultaneous entries overlap
            myPreviousRearExitTime = entryTime;
        }
        updateNetTimeGap();
        myVehiclesOnDet[&veh] = entryTime;
        myEnteredVehicleNumber++;
#ifdef DEBUG_E1_NOTIFY_MOVE
        if (DEBUG_COND) {
            std::cout << SIMTIME << " det=" << getID() << " enteredVeh=" << veh.getID() << "\n";
        }
#endif
    }
    double oldBackPos = oldPos - veh.getVehicleType().getLength();
    double newBackPos = newPos - veh.getVehicleType().getLength();
    if (newBackPos > myEndPosition) {
        // vehicle passed the detector (it may have changed onto this lane somewhere past the detector)
        // assert(!MSGlobals::gSemiImplicitEulerUpdate || newSpeed > 0 || myVehiclesOnDet.find(&veh) == myVehiclesOnDet.end());
        // assertion is invalid in case of teleportation
        if (oldBackPos <= myEndPosition) {
            const std::map<SUMOTrafficObject*, double>::iterator it = myVehiclesOnDet.find(&veh);
            if (it != myVehiclesOnDet.end()) {
                const double entryTime = it->second;
                const double leaveTime = SIMTIME + MSCFModel::passingTime(oldBackPos, myEndPosition, newBackPos, oldSpeed, newSpeed);
                myVehiclesOnDet.erase(it);
                assert(entryTime <= leaveTime);
                myVehicleDataCont.push_back(VehicleData(veh, entryTime, leaveTime, false, myEndPosition - myPosition));
                myLastLeaveTime = leaveTime;
                recordRearExit(entryTime, leaveTime);
#ifdef DEBUG_E1_NOTIFY_MOVE
                if (DEBUG_COND) {
                    std::cout << SIMTIME << " det=" << getID() << " leftVeh=" << veh.getID() << " oldBackPos=" << oldBackPos << " newBackPos=" << newBackPos << "\n";
                }
#endif
            } else {
#ifdef DEBUG_E1_NOTIFY_MOVE
                if (DEBUG_COND) {
                    std::cout << SIMTIME << " det=" << getID() << " leftVeh=" << veh.getID() << " oldBackPos=" << oldBackPos << " newBackPos=" << newBackPos << " (notFound)\n";
                }
#endif
            }
        } else {
            // vehicle is already beyond the detector...
            // This can happen even if it is still registered in myVehiclesOnDet, e.g., after teleport.
            const std::map<SUMOTrafficObject*, double>::iterator it = myVehiclesOnDet.find(&veh);
            if (it != myVehiclesOnDet.end()) {
                const double entryTime = it->second;
                myVehiclesOnDet.erase(it);
                recordRearExit(entryTime, INVALID_DOUBLE);
            }
#ifdef DEBUG_E1_NOTIFY_MOVE
            if (DEBUG_COND) {
                std::cout << SIMTIME << " det=" << getID() << " leftVeh=" << veh.getID() << " oldBackPos=" << oldBackPos << " newBackPos=" << newBackPos << " (unusual)\n";
            }
#endif
        }
        return false;
    }
    // vehicle stays on the detector
    return true;
}


bool
MSInductLoop::notifyLeave(SUMOTrafficObject& veh, double lastPos, MSMoveReminder::Notification reason, const MSLane* /* enteredLane */) {
    if (veh.isPerson() && myDetectPersons != (int)PersonMode::NONE) {
        const int lastDir = lastPos < 0 ? MSPModel::BACKWARD : MSPModel::FORWARD;
        notifyMovePerson(dynamic_cast<MSTransportable*>(&veh), lastDir, lastPos);
    }
    if (MSGlobals::gUseMesoSim && MSGlobals::gMesoInterpolatePos && !veh.isPerson()) {
        const MEVehicle& mesoveh = static_cast<const MEVehicle&>(veh);
        const MESegment* const segment = mesoveh.getSegment();
        if (segment != nullptr && segment == mySegment
                && reason <= MSMoveReminder::NOTIFICATION_SEGMENT
                && (segment->numQueues() == 1 || mesoveh.getQueIndex() == myLane->getIndex())
                && vehicleApplies(veh)) {
            myEnteredVehicleNumber++;
        }
        const auto it = myMesoPositionSamples.find(&mesoveh);
        if (it == myMesoPositionSamples.end()) {
            return false;
        }
        const bool reachedSegmentEnd = reason <= MSMoveReminder::NOTIFICATION_SEGMENT;
        const double time = reachedSegmentEnd ? STEPS2TIME(mesoveh.getEventTime()) : SIMTIME;
        bool covering = it->second.position >= myPosition;
        if (segment == mySegment && mesoveh.getQueIndex() >= 0) {
            const double position = reachedSegmentEnd ? (segment->getIndex() + 1) * segment->getLength()
                                    : mesoveh.getPositionOnLane();
            covering = sampleMesoPosition(mesoveh, it->second, position, time) && it->second.position >= myPosition;
        }
        if (covering) {
            // The vehicle leaves this detector when its front clears the segment.
            myMesoSampleLeaveTime = MAX2(myMesoSampleLeaveTime, time);
        }
        myMesoPositionSamples.erase(it);
        return false;
    }
    if (MSGlobals::gUseMesoSim && reason <= MSMoveReminder::NOTIFICATION_SEGMENT && vehicleApplies(veh)) {
        MEVehicle* mesoveh = dynamic_cast<MEVehicle*>(&veh);
        assert(mesoveh != nullptr);
        const MESegment* seg = mesoveh->getSegment();
        if (seg != nullptr && (seg->numQueues() == 1 || mesoveh->getQueIndex() == myLane->getIndex())) {
            // interpolate movement + 1 extra second
            // We can only interpolate the passing time at the detector after the vehicle leaves the segment. Consequently our information is always out of date
            // (by the time the current vehicle left, the follower vehicle should already have reached the detector so the estimated time gap to the last detection is always too large)
            // the prior implementation used seg->getBlockTime() which included the headway which somewhat worked around this deficit by accident
            const SUMOTime inLeaveTime = mesoveh->getEventTime() - TIME2STEPS((seg->getLength() - mySegmentPos - mesoveh->getLength()) / myLane->getSpeedLimit());
            //std::cout << SIMTIME << " det=" << getID() << " veh=" << veh.getID() << " et=" << STEPS2TIME(mesoveh->getEventTime()) << " inLeaveTime=" << STEPS2TIME(inLeaveTime) << "\n";
            auto q = seg->getQueue(mesoveh->getQueIndex());
            if (q.size() > 1 && vehicleApplies(*q[q.size() - 2])) {
                myLastMesoLeaveTimes.push(inLeaveTime + TIME2STEPS(seg->getLastHeadwaySeconds()));
                //std::cout << "    inLeaveTime2=" << (STEPS2TIME(inLeaveTime) + seg->getLastHeadwaySeconds()) << "\n";
            }
            myLastMesoLeaveTimes.push(inLeaveTime);
            myEnteredVehicleNumber++;
        }
        return false;
    }
    if (reason != MSMoveReminder::NOTIFICATION_JUNCTION || (veh.isPerson() && myDetectPersons != (int)PersonMode::NONE)) {
#ifdef HAVE_FOX
        ScopedLocker<> lock(myNotificationMutex, myNeedLock);
#endif
        const std::map<SUMOTrafficObject*, double>::iterator it = myVehiclesOnDet.find(&veh);
        if (it != myVehiclesOnDet.end()) {
            const double entryTime = it->second;
            const double leaveTime = SIMTIME + TS;
            myVehiclesOnDet.erase(it);
            myVehicleDataCont.push_back(VehicleData(veh, entryTime, leaveTime, true));
            myLastLeaveTime = leaveTime;
            recordRearExit(entryTime, INVALID_DOUBLE);
        }
        return false;
    }
    return true;
}


double
MSInductLoop::getSpeed(const int offset) const {
    const std::vector<VehicleData>& d = collectVehiclesOnDet(SIMSTEP - offset);
    return d.empty() ? -1. : std::accumulate(d.begin(), d.end(), 0.0, speedSum) / (double) d.size();
}


double
MSInductLoop::getVehicleLength(const int offset) const {
    const std::vector<VehicleData>& d = collectVehiclesOnDet(SIMSTEP - offset);
    return d.empty() ? -1. : std::accumulate(d.begin(), d.end(), 0.0, lengthSum) / (double)d.size();
}


double
MSInductLoop::getOccupancy() const {
    if (myOverrideTime >= 0) {
        return myOverrideTime < TS ? (TS - myOverrideTime) / TS * 100 : 0;
    }
    const SUMOTime tbeg = SIMSTEP - DELTA_T;
    double occupancy = 0;
    const double csecond = SIMTIME;
    for (const VehicleData& i : collectVehiclesOnDet(tbeg, false, false, true)) {
        const double leaveTime = i.leaveTimeM == HAS_NOT_LEFT_DETECTOR ? csecond : MIN2(i.leaveTimeM, csecond);
        const double entryTime = MAX2(i.entryTimeM, STEPS2TIME(tbeg));
        occupancy += MIN2(leaveTime - entryTime, TS);
    }
    return occupancy / TS * 100.;
}


double
MSInductLoop::getEnteredNumber(const int offset) const {
    if (myOverrideTime >= 0) {
        return myOverrideTime < TS ? 1 : 0;
    }
    return (double)collectVehiclesOnDet(SIMSTEP - offset, true, true).size();
}


std::vector<std::string>
MSInductLoop::getVehicleIDs(const int offset) const {
    std::vector<std::string> ret;
    for (const VehicleData& i : collectVehiclesOnDet(SIMSTEP - offset, true, true)) {
        ret.push_back(i.idM);
    }
    return ret;
}


double
MSInductLoop::getTimeSinceLastDetection() const {
    if (myOverrideTime >= 0) {
        return myOverrideTime;
    }
    if (myVehiclesOnDet.size() != 0) {
        // detector is occupied
        return 0;
    }
    if (MSGlobals::gUseMesoSim) {
        //std::cout << SIMTIME << " det=" << getID() << " qBefore=" << myNextMesoLeaveTimes.size() << " last=" << STEPS2TIME(getLastDetectionTime()) << " qAfter=" << myNextMesoLeaveTimes.size() << " top=" << (myNextMesoLeaveTimes.empty() ? -1 : myNextMesoLeaveTimes.top()) << "\n";
        return SIMTIME - STEPS2TIME(getLastDetectionTime());
    }
    return SIMTIME - myLastLeaveTime;
}


void
MSInductLoop::recordRearExit(const double entryTime, const double leaveTime) {
    const bool beforeLastEntry = myLastFrontEntryTime != INVALID_DOUBLE && entryTime < myLastFrontEntryTime;
    if (leaveTime == INVALID_DOUBLE) {
        myLastRearExitTime = INVALID_DOUBLE;
        if (beforeLastEntry) {
            // keep the current gap because the exit that determines it is unknown
            myLastFrontEntryTime = INVALID_DOUBLE;
        }
        return;
    }
    if (myLastRearExitTime == INVALID_DOUBLE || leaveTime > myLastRearExitTime) {
        myLastRearExitTime = leaveTime;
    }
    if (beforeLastEntry) {
        if (myPreviousRearExitTime == INVALID_DOUBLE || leaveTime > myPreviousRearExitTime) {
            myPreviousRearExitTime = leaveTime;
        }
        updateNetTimeGap();
    }
}


void
MSInductLoop::updateNetTimeGap() {
    // Vehicles on different lanes may move in any order within a step, so a leader may be processed after its follower.
    const bool covered = std::any_of(myVehiclesOnDet.begin(), myVehiclesOnDet.end(),
    [this](const std::pair<SUMOTrafficObject* const, double>& item) {
        return item.second < myLastFrontEntryTime;
    });
    if (covered) {
        myLastNetTimeGap = 0;
    } else if (myPreviousRearExitTime != INVALID_DOUBLE) {
        myLastNetTimeGap = MAX2(0., myLastFrontEntryTime - myPreviousRearExitTime);
    }
}


double
MSInductLoop::getLastNetTimeGap() const {
#ifdef HAVE_FOX
    ScopedLocker<> lock(myNotificationMutex, myNeedLock);
#endif
    return myLastNetTimeGap;
}


double
MSInductLoop::getDisplayTimeSinceLastDetection() const {
    if (mySegment != nullptr && MSGlobals::gMesoInterpolatePos) {
        return myMesoDisplayGap.load(std::memory_order_relaxed);
    }
    return getTimeSinceLastDetection();
}


void
MSInductLoop::saveState(OutputDevice& out) const {
    out.openTag(SUMO_TAG_INDUCTION_LOOP);
    out.writeAttr(SUMO_ATTR_ID, getID());
    const bool interpolate = mySegment != nullptr && MSGlobals::gMesoInterpolatePos;
    out.writeAttr(SUMO_ATTR_TIME, interpolate ? myMesoSampleLeaveTime : myLastLeaveTime);
    if (interpolate) {
        std::map<std::string, MesoPositionSample> sorted;
        for (const auto& item : myMesoPositionSamples) {
            sorted.emplace(item.first->getID(), item.second);
        }
        std::vector<std::string> state;
        for (const auto& item : sorted) {
            state.push_back(item.first);
            state.push_back(toString(item.second.position, 12));
            state.push_back(toString(item.second.time, 12));
        }
        out.writeAttr(SUMO_ATTR_STATE, toString(state));
    }
    if (mySegment != nullptr) {
        out.writeAttr(SUMO_ATTR_NEXT, getTimes(myNextMesoLeaveTimes, SIMSTEP));
        out.writeAttr(SUMO_ATTR_LAST, getTimes(myLastMesoLeaveTimes, SIMSTEP));
        // used for the next detection when a vehicle leaves the segment
        out.writeAttr(SUMO_ATTR_HEADWAY, toString<SUMOTime>(mySegment->getLastHeadway()));
    } else {
        if (myLastRearExitTime != INVALID_DOUBLE && myVehiclesOnDet.empty()) {
            out.writeAttr(SUMO_ATTR_LAST_REAR_EXIT, myLastRearExitTime);
        }
        if (myLastNetTimeGap >= 0) {
            out.writeAttr(SUMO_ATTR_NET_TIME_GAP, myLastNetTimeGap);
        }
    }
    out.closeTag();
}


void
MSInductLoop::loadState(const SUMOSAXAttributes& attrs, const SUMOTime offset) {
    bool ok = true;
    myLastLeaveTime = attrs.get<double>(SUMO_ATTR_TIME, getID().c_str(), ok) - STEPS2TIME(offset);
    if (attrs.hasAttribute(SUMO_ATTR_LAST_REAR_EXIT)) {
        myLastRearExitTime = attrs.get<double>(SUMO_ATTR_LAST_REAR_EXIT, getID().c_str(), ok) - STEPS2TIME(offset);
    } else {
        myLastRearExitTime = INVALID_DOUBLE;
    }
    myLastFrontEntryTime = INVALID_DOUBLE;
    myLastNetTimeGap = attrs.getOpt<double>(SUMO_ATTR_NET_TIME_GAP, getID().c_str(), ok, -1);
    if (mySegment != nullptr) {
        for (const std::string& t : StringTokenizer(attrs.getString(SUMO_ATTR_NEXT)).getVector()) {
            myNextMesoLeaveTimes.push(StringUtils::toLong(t) - offset);
        }
        for (const std::string& t : StringTokenizer(attrs.getString(SUMO_ATTR_LAST)).getVector()) {
            myLastMesoLeaveTimes.push(StringUtils::toLong(t) - offset);
        }
        mySegment->setLastHeadway(StringUtils::toLong(attrs.getString(SUMO_ATTR_HEADWAY)));
        if (MSGlobals::gMesoInterpolatePos) {
            myMesoSampleLeaveTime = myLastLeaveTime;
            StringTokenizer state(attrs.getStringSecure(SUMO_ATTR_STATE, ""));
            MSVehicleControl& vc = MSNet::getInstance()->getVehicleControl();
            while (state.hasNext()) {
                MEVehicle* const vehicle = static_cast<MEVehicle*>(vc.getVehicle(state.next()));
                const double position = StringUtils::toDouble(state.next());
                const double time = StringUtils::toDouble(state.next()) - STEPS2TIME(offset);
                if (vehicle != nullptr && vehicle->getSegment() == mySegment) {
                    myMesoPositionSamples.emplace(vehicle, MesoPositionSample{position, time});
                }
            }
        }
    }
}


double
MSInductLoop::getOccupancyTime() const {
#ifdef HAVE_FOX
    ScopedLocker<> lock(myNotificationMutex, myNeedLock);
#endif
    if (myOverrideTime >= 0) {
        return SIMTIME - myOverrideEntryTime;
    }
    if (myVehiclesOnDet.size() == 0) {
        // detector is unoccupied
        return 0;
    } else {
        double minEntry = std::numeric_limits<double>::max();
        for (const auto& i : myVehiclesOnDet) {
            minEntry = MIN2(i.second, minEntry);
        }
        return SIMTIME - minEntry;
    }
}


double
MSInductLoop::getArrivalDelay() const {
#ifdef HAVE_FOX
    ScopedLocker<> lock(myNotificationMutex, myNeedLock);
#endif
    MSVehicleControl& vc = MSNet::getInstance()->getVehicleControl();
    double result = -INVALID_DOUBLE;
    for (const auto& item : collectVehiclesOnDet(SIMSTEP - DELTA_T)) {
        SUMOVehicle* v = vc.getVehicle(item.idM);
        if (v != nullptr) {
            MSBaseVehicle* veh = dynamic_cast<MSBaseVehicle*>(v);
            double ad = veh->getStopArrivalDelay();
            if (ad != INVALID_DOUBLE) {
                result = MAX2(result, ad);
            }
        }
    }
    return result;
}


void
MSInductLoop::discardOldTimes(TimeQueue& tq, SUMOTime now) {
    // discard times in the past except for the latest one
    SUMOTime last = tq.top();
    if (tq.size() > 1) {
        tq.pop();
        while (tq.size() > 0 && tq.top() < now) {
            last = tq.top();
            tq.pop();
        }
        tq.push(last);
    }
}


std::vector<SUMOTime>
MSInductLoop::getTimes(TimeQueue tq, SUMOTime now) {
    std::vector<SUMOTime> result;
    if (!tq.empty()) {
        // the next query discards them anyway
        discardOldTimes(tq, now);
    }
    while (!tq.empty()) {
        result.push_back(tq.top());
        tq.pop();
    }
    return result;
}


SUMOTime
MSInductLoop::getLastDetectionTime() const {
    if (myOverrideTime >= 0) {
        return SIMSTEP - TIME2STEPS(myOverrideTime);
    }
    if (myVehiclesOnDet.size() != 0) {
        return MSNet::getInstance()->getCurrentTimeStep();
    }
    const SUMOTime now = SIMSTEP;
    if (MSGlobals::gUseMesoSim && MSGlobals::gMesoInterpolatePos) {
        sampleMesoVehicles(now);
        for (const auto& entry : myMesoPositionSamples) {
            if (entry.second.position >= myPosition) {
                return now;
            }
        }
        return TIME2STEPS(myMesoSampleLeaveTime);
    }
    if (MSGlobals::gUseMesoSim
            && !myNextMesoLeaveTimes.empty()
            && myNextMesoLeaveTimes.top() < now) {
        discardOldTimes(myNextMesoLeaveTimes, now);
        SUMOTime last = myNextMesoLeaveTimes.top();
        if (!myLastMesoLeaveTimes.empty() && myLastMesoLeaveTimes.top() < now) {
            discardOldTimes(myLastMesoLeaveTimes, now);
            last = MAX2(last, myLastMesoLeaveTimes.top());
        }
        //std::cout << SIMTIME << " det=" << getID() << " result=" << last << " last=" << myNextMesoLeaveTimes.top() << " last2=" << (myLastMesoLeaveTimes.size() > 0 ? myLastMesoLeaveTimes.top() : -1) << "\n";
        return last;
    }
    return TIME2STEPS(myLastLeaveTime);
}


double
MSInductLoop::getIntervalOccupancy(bool lastInterval) const {
    double occupancy = 0;
    const double csecond = lastInterval ? STEPS2TIME(myLastIntervalEnd) : SIMTIME;
    const double aggTime = csecond - STEPS2TIME(lastInterval ? myLastIntervalBegin : myLastIntervalEnd);
    if (aggTime == 0) {
        return 0;
    }
    for (const VehicleData& i : collectVehiclesOnDet(myLastIntervalEnd, false, false, true, lastInterval)) {
        const double leaveTime = i.leaveTimeM == HAS_NOT_LEFT_DETECTOR ? csecond : MIN2(i.leaveTimeM, csecond);
        const double entryTime = MAX2(i.entryTimeM, STEPS2TIME(lastInterval ? myLastIntervalBegin : myLastIntervalEnd));
        occupancy += MIN2(leaveTime - entryTime, aggTime);
    }
    return occupancy / aggTime * 100.;
}


double
MSInductLoop::getIntervalMeanSpeed(bool lastInterval) const {
    const std::vector<VehicleData>& d = collectVehiclesOnDet(myLastIntervalEnd, false, false, false, lastInterval);
    return d.empty() ? -1. : std::accumulate(d.begin(), d.end(), 0.0, speedSum) / (double) d.size();
}


int
MSInductLoop::getIntervalVehicleNumber(bool lastInterval) const {
    return (int)collectVehiclesOnDet(myLastIntervalEnd, false, false, false, lastInterval).size();
}


std::vector<std::string>
MSInductLoop::getIntervalVehicleIDs(bool lastInterval) const {
    std::vector<std::string> ret;
    for (const VehicleData& i : collectVehiclesOnDet(myLastIntervalEnd, false, false, false, lastInterval)) {
        ret.push_back(i.idM);
    }
    return ret;
}


void
MSInductLoop::overrideTimeSinceDetection(double time) {
    myOverrideTime = time;
    if (time < 0) {
        myOverrideEntryTime = -1;
    } else {
        const double entryTime = MAX2(0.0, SIMTIME - time);
        if (myOverrideEntryTime >= 0) {
            // maintain earlier entry time to achive continous detection
            myOverrideEntryTime = MIN2(myOverrideEntryTime, entryTime);
        } else {
            myOverrideEntryTime = entryTime;
        }
    }
}

void
MSInductLoop::writeXMLDetectorProlog(OutputDevice& dev) const {
    dev.writeXMLHeader("detector", "det_e1_file.xsd");
}


void
MSInductLoop::writeXMLOutput(OutputDevice& dev, SUMOTime startTime, SUMOTime stopTime) {
    if (dev.isNull()) {
        reset();
        return;
    }
    const double t(STEPS2TIME(stopTime - startTime));
    double occupancy = 0.;
    double speedSum = 0.;
    double lengthSum = 0.;
    int contrib = 0;
    // to approximate the space mean speed
    double inverseSpeedSum = 0.;
    for (const VehicleData& vData : myVehicleDataCont) {
        const double timeOnDetDuringInterval = vData.leaveTimeM - MAX2(STEPS2TIME(startTime), vData.entryTimeM);
        occupancy += MIN2(timeOnDetDuringInterval, t);
        if (!vData.leftEarlyM) {
            speedSum += vData.speedM;
            assert(vData.speedM > 0.);
            inverseSpeedSum += 1. / vData.speedM;
            lengthSum += vData.lengthM;
            contrib++;
        }
    }
    if (MSGlobals::gUseMesoSim) {
        contrib = myEnteredVehicleNumber;
    }
    const double flow = (double)contrib / t * 3600.;
    for (std::map< SUMOTrafficObject*, double >::const_iterator i = myVehiclesOnDet.begin(); i != myVehiclesOnDet.end(); ++i) {
        occupancy += STEPS2TIME(stopTime) - MAX2(STEPS2TIME(startTime), i->second);
    }
    occupancy *= 100. / t;
    const double meanSpeed = contrib != 0 ? speedSum / (double)contrib : -1;
    const double harmonicMeanSpeed = contrib != 0 ? (double)contrib / inverseSpeedSum : -1;
    const double meanLength = contrib != 0 ? lengthSum / (double)contrib : -1;
    dev.openTag(SUMO_TAG_INTERVAL).writeTime(SUMO_ATTR_BEGIN, startTime).writeTime(SUMO_ATTR_END, stopTime);
    dev.writeAttr(SUMO_ATTR_ID, StringUtils::escapeXML(getID())).writeAttr("nVehContrib", contrib);
    dev.writeAttr("flow", flow).writeAttr("occupancy", occupancy).writeAttr("speed", meanSpeed).writeAttr("harmonicMeanSpeed", harmonicMeanSpeed);
    dev.writeAttr("length", meanLength).writeAttr("nVehEntered", myEnteredVehicleNumber).closeTag();
    reset();
}


bool
MSInductLoop::sampleMesoPosition(const MEVehicle& vehicle, MesoPositionSample& sample, double position, double time) const {
    const double clearPosition = myEndPosition + vehicle.getLength();
    if (position > clearPosition) {
        double clearTime = time;
        if (sample.position <= clearPosition) {
            const double fraction = (clearPosition - sample.position) / (position - sample.position);
            clearTime = sample.time + fraction * MAX2(0., time - sample.time);
        }
        myMesoSampleLeaveTime = MAX2(myMesoSampleLeaveTime, clearTime);
        return false;
    }
    sample.position = MAX2(sample.position, position);
    sample.time = MAX2(sample.time, time);
    return true;
}


void
MSInductLoop::sampleMesoVehicles(SUMOTime now) const {
    if (myLastMesoSampleStep == now) {
        return;
    }
    myLastMesoSampleStep = now;
    for (auto it = myMesoPositionSamples.begin(); it != myMesoPositionSamples.end();) {
        const MEVehicle& vehicle = *it->first;
        const double position = vehicle.getPositionOnLane();
        if (sampleMesoPosition(vehicle, it->second, position, STEPS2TIME(now))) {
            ++it;
        } else {
            it = myMesoPositionSamples.erase(it);
        }
    }
}


void
MSInductLoop::detectorUpdate(const SUMOTime step) {
    if (MSGlobals::gUseMesoSim && MSGlobals::gMesoInterpolatePos) {
        sampleMesoVehicles(step);
        if (myNeedLock) {
            myMesoDisplayGap.store(getTimeSinceLastDetection(), std::memory_order_relaxed);
        }
    }
    if (myDetectPersons == (int)PersonMode::NONE) {
        return;
    }
    if (myLane->hasPedestrians()) {
        for (MSTransportable* p : myLane->getEdge().getPersons()) {
            if (p->getLane() != myLane || !vehicleApplies(*p)) {
                continue;
            }
            notifyMovePerson(p, p->getDirection(), p->getPositionOnLane());
        }
    }
}


void
MSInductLoop::notifyMovePerson(MSTransportable* p, int dir, double pos) {
    if (personApplies(*p, dir)) {
        const double newSpeed = p->getSpeed();
        const double newPos = (dir == MSPModel::FORWARD
                               ? pos
                               // position relative to detector
                               : myPosition - (pos - myPosition));
        const double oldPos = newPos - SPEED2DIST(newSpeed);
        if (oldPos - p->getVehicleType().getLength() <= myPosition) {
            notifyMove(*p, oldPos, newPos, newSpeed);
        }
    }
}


std::vector<MSInductLoop::VehicleData>
MSInductLoop::collectVehiclesOnDet(SUMOTime tMS, bool includeEarly, bool leaveTime, bool forOccupancy, bool lastInterval) const {
#ifdef HAVE_FOX
    ScopedLocker<> lock(myNotificationMutex, myNeedLock);
#endif
    const double t = STEPS2TIME(tMS);
    std::vector<VehicleData> ret;
    for (const VehicleData& i : myVehicleDataCont) {
        if ((includeEarly || !i.leftEarlyM) && (!lastInterval || i.entryTimeM < t)) {
            if (i.entryTimeM >= t || (leaveTime && i.leaveTimeM >= t)) {
                ret.push_back(i);
            }
        }
    }
    for (const VehicleData& i : myLastVehicleDataCont) {
        if (includeEarly || !i.leftEarlyM) {
            if ((!lastInterval && (i.entryTimeM >= t || (leaveTime && i.leaveTimeM >= t)))
                    || (lastInterval && i.leaveTimeM <= t + STEPS2TIME(myLastIntervalEnd - myLastIntervalBegin))) { // TODO: check duration of last interval
                ret.push_back(i);
            }
        }
    }
    for (const auto& i : myVehiclesOnDet) {
        if ((!lastInterval && (i.second >= t || leaveTime || forOccupancy))
                || (lastInterval && i.second < t && t - i.second < STEPS2TIME(DELTA_T))) { // no need to check leave time, they are still on the detector
            SUMOTrafficObject* const v = i.first;
            VehicleData d(*v, i.second, HAS_NOT_LEFT_DETECTOR, false);
            d.speedM = v->getSpeed();
            ret.push_back(d);
        }
    }
    return ret;
}


MSInductLoop::VehicleData::VehicleData(const SUMOTrafficObject& v, double entryTimestep,
                                       double leaveTimestep, const bool leftEarly, const double detLength)
    : idM(v.getID()), lengthM(v.getVehicleType().getLength()), entryTimeM(entryTimestep), leaveTimeM(leaveTimestep),
      speedM((v.getVehicleType().getLength() + detLength) / MAX2(leaveTimestep - entryTimestep, NUMERICAL_EPS)), typeIDM(v.getVehicleType().getID()),
      leftEarlyM(leftEarly) {}


void
MSInductLoop::clearState(SUMOTime time) {
    myLastLeaveTime = STEPS2TIME(time);
    myLastRearExitTime = INVALID_DOUBLE;
    myLastFrontEntryTime = INVALID_DOUBLE;
    myLastNetTimeGap = -1;
    myEnteredVehicleNumber = 0;
    myLastVehicleDataCont.clear();
    myVehicleDataCont.clear();
    myVehiclesOnDet.clear();
    myNextMesoLeaveTimes = TimeQueue();
    myLastMesoLeaveTimes = TimeQueue();
    myMesoPositionSamples.clear();
    myLastMesoSampleStep = SUMOTime_MIN;
    myMesoSampleLeaveTime = STEPS2TIME(time);
    myMesoDisplayGap.store(0., std::memory_order_relaxed);
}

/****************************************************************************/
