/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2011-2026 German Aerospace Center (DLR) and others.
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
/// @file    MSInstantInductLoop.cpp
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @author  Michael Behrisch
/// @date    2011-09.08
///
// An instantaneous induction loop
/****************************************************************************/
#include <config.h>

#include "MSInstantInductLoop.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <numeric>
#include <string_view>
#include <utility>
#ifdef HAVE_FOX
#include <utils/common/ScopedLocker.h>
#endif
#include <utils/common/WrappingCommand.h>
#include <utils/common/ToString.h>
#include <microsim/MSEventControl.h>
#include <microsim/MSEdge.h>
#include <microsim/MSLane.h>
#include <microsim/MSVehicle.h>
#include <microsim/MSNet.h>
#include <microsim/transportables/MSTransportable.h>
#include <microsim/transportables/MSPModel.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/UtilExceptions.h>
#include <utils/common/StringUtils.h>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/router/IntermodalEdge.h>


// ===========================================================================
// method definitions
// ===========================================================================
MSInstantInductLoop::MSInstantInductLoop(const std::string& id,
        OutputDevice& od, MSLane* const lane, double positionInMeters,
        const std::string name, const std::string& vTypes,
        const std::string& nextEdges,
        int detectPersons) :
    MSMoveReminder(id, lane),
    MSDetectorFileOutput(id, vTypes, nextEdges, detectPersons),
    myName(name),
    myOutputDevice(od),
    myPosition(positionInMeters), myLastExitTime(-1) {
    assert(myPosition >= 0 && myPosition <= myLane->getLength());
    writeXMLDetectorProlog(od);
}


MSInstantInductLoop::~MSInstantInductLoop() {
}

bool
MSInstantInductLoop::notifyEnter(SUMOTrafficObject& veh, Notification reason, const MSLane* /*enteredLane*/) {
    const bool carrier = veh.isVehicle() && myDetectPersons > (int)PersonMode::WALK;
    if (!carrier && !vehicleApplies(veh)) {
        return false;
    }
#ifdef HAVE_FOX
    ScopedLocker<> lock(myNotificationMutex, MSGlobals::gNumSimThreads > 1);
#endif
    double pos = veh.getPositionOnLane();
    double backPos = veh.getBackPositionOnLane(myLane);
    if (veh.isPerson()) {
        MSTransportable& person = static_cast<MSTransportable&>(veh);
        const int direction = person.getDirection();
        if ((myDetectPersons & (int)PersonMode::WALK) == 0) {
            return false;
        }
        const double startPos = reason == NOTIFICATION_JUNCTION && !myLane->isWalkingArea()
                                ? (direction == MSPModel::FORWARD ? 0. : myLane->getLength()) : pos;
        myWalkingPositions[&person] = {startPos, direction};
        if (!personApplies(person, direction)) {
            return true;
        }
        if (direction == MSPModel::BACKWARD) {
            pos = 2 * myPosition - pos;
        }
        backPos = pos - person.getVehicleType().getLength();
    }
    if (reason != NOTIFICATION_JUNCTION) { // the junction case is handled in notifyMove
        if (backPos >= myPosition && !veh.isPerson()) {
            return false;
        }
        if (pos >= myPosition && backPos < myPosition) {
            double entryTime = SIMTIME;
            if (myLastExitTime >= 0) {
                write("enter", entryTime, veh, veh.getSpeed(), "gap", entryTime - myLastExitTime);
            } else {
                write("enter", entryTime, veh, veh.getSpeed());
            }
            myEntryTimes[&veh] = entryTime;
        }
    }
    return true;
}


bool
MSInstantInductLoop::notifyMove(SUMOTrafficObject& veh, double oldPos,
                                double newPos, double newSpeed) {
    if (veh.isPerson()) {
        // Sample walking positions once in detectorUpdate, regardless of the pedestrian model.
        return true;
    }
    const bool carrier = veh.isVehicle() && myDetectPersons > (int)PersonMode::WALK;
    if (!carrier && !vehicleApplies(veh)) {
        return false;
    }
#ifdef HAVE_FOX
    ScopedLocker<> lock(myNotificationMutex, MSGlobals::gNumSimThreads > 1);
#endif
    return updateMovement(veh, oldPos, newPos, newSpeed);
}


bool
MSInstantInductLoop::updateMovement(SUMOTrafficObject& veh, double oldPos, double newPos, double newSpeed) {
    if (newPos < myPosition) {
        return true;
    }

    const double oldSpeed = veh.getPreviousSpeed();
    double enterSpeed = MSGlobals::gSemiImplicitEulerUpdate ? newSpeed : oldSpeed; // NOTE: For the euler update, the vehicle is assumed to travel at constant speed for the whole time step

    if (newPos >= myPosition && oldPos < myPosition/* && static_cast<MSVehicle&>(veh).getLane() == myLane*/) {
        const double timeBeforeEnter = MSCFModel::passingTime(oldPos, myPosition, newPos, oldSpeed, newSpeed);
        const double entryTime = SIMTIME - TS + timeBeforeEnter;
        // A pedestrian sample can end at the lane boundary partway through this step.
        enterSpeed = veh.isPerson() ? newSpeed : MSCFModel::speedAfterTime(timeBeforeEnter, oldSpeed, newPos - oldPos);
        if (myLastExitTime >= 0) {
            write("enter", entryTime, veh, enterSpeed, "gap", entryTime - myLastExitTime);
        } else {
            write("enter", entryTime, veh, enterSpeed);
        }
        myEntryTimes[&veh] = entryTime;
    }
    const double newBackPos = newPos - veh.getVehicleType().getLength();
    const double oldBackPos = oldPos - veh.getVehicleType().getLength();
    if (newBackPos > myPosition) {
        std::map<SUMOTrafficObject*, double>::iterator i = myEntryTimes.find(&veh);
        if (i != myEntryTimes.end()) {
            // vehicle passed the detector
            const double timeBeforeLeave = MSCFModel::passingTime(oldBackPos, myPosition, newBackPos, oldSpeed, newSpeed);
            const double leaveTime = SIMTIME - TS + timeBeforeLeave;
            if (veh.isVehicle() && detectsPersons() && oldPos >= myPosition && !myOutputDevice.isNull()) {
                // Boarding and alighting happen before the carrier moves in this step.
                updateRiders(veh, SIMTIME - TS, newSpeed, false);
            }
            if (write("leave", leaveTime, veh, newSpeed, "occupancy", leaveTime - i->second)) {
                myLastExitTime = leaveTime;
            }
            myEntryTimes.erase(i);
        }
        return false;
    }
    // Vehicle stays on the detector. A pedestrian must have a recorded entry.
    if (!veh.isPerson() || myEntryTimes.count(&veh) != 0) {
        write("stay", SIMTIME, veh, newSpeed);
    }
    return true;
}


bool
MSInstantInductLoop::write(const char* state, double t, const SUMOTrafficObject& veh, double speed,
                           const char* add, double addValue) {
    if (myOutputDevice.isNull()) {
        return false;
    }
    if (veh.isVehicle() && detectsPersons()) {
        const std::string_view eventState(state);
        if (eventState == "leave") {
            return leaveRiders(veh, t, speed, add != nullptr);
        }
        updateRiders(veh, t, speed, eventState == "stay");
        return true;
    }
    // Detectors sharing a file must wait to write until all simulation threads are done.
    myEvents.push_back({t, veh.getNumericalID(), state, veh.getID(), speed, veh.getVehicleType().getLength(), veh.getVehicleType().getID(), add, addValue});
    return true;
}


bool
MSInstantInductLoop::leaveRiders(const SUMOTrafficObject& carrier, double t, double speed, bool completed) {
    const auto riders = myRiderEntries.find(&carrier);
    if (riders == myRiderEntries.end()) {
        return false;
    }
    const bool hadRiders = !riders->second.empty();
    for (const auto& rider : riders->second) {
        Event event = rider.second;
        event.state = "leave";
        event.speed = speed;
        event.add = completed ? "occupancy" : nullptr;
        event.addValue = t - event.time;
        event.time = t;
        myEvents.push_back(event);
    }
    myRiderEntries.erase(riders);
    return hadRiders;
}


void
MSInstantInductLoop::updateRiders(const SUMOTrafficObject& carrier, double t, double speed, bool writeStay) {
    auto& riders = myRiderEntries[&carrier];
    std::map<long long int, Event> active;
    for (const MSTransportable* person : static_cast<const SUMOVehicle&>(carrier).getPersons()) {
        if (!personApplies(*person, MSPModel::FORWARD) || !vehicleApplies(*person)) {
            continue;
        }
        const auto previous = riders.find(person->getNumericalID());
        if (previous == riders.end()) {
            const Event entry{t, person->getNumericalID(), "enter", person->getID(), speed,
                              person->getVehicleType().getLength(), person->getVehicleType().getID(),
                              myLastExitTime >= 0 ? "gap" : nullptr, t - myLastExitTime};
            myEvents.push_back(entry);
            active.emplace(entry.numericalID, entry);
        } else {
            Event event = previous->second;
            event.state = "stay";
            event.time = t;
            event.speed = speed;
            event.add = nullptr;
            if (writeStay) {
                myEvents.push_back(event);
            }
            active.emplace(event.numericalID, previous->second);
        }
    }
    for (const auto& rider : riders) {
        if (active.count(rider.first) == 0) {
            Event event = rider.second;
            event.state = "leave";
            event.time = t;
            event.speed = speed;
            event.add = nullptr;
            myEvents.push_back(event);
        }
    }
    riders.swap(active);
}


void
MSInstantInductLoop::updateWalkingMovement(MSTransportable& person, double oldPos, double newPos, int direction) {
    if (direction == MSPModel::BACKWARD) {
        oldPos = 2 * myPosition - oldPos;
        newPos = 2 * myPosition - newPos;
    }
    if (newPos >= oldPos && oldPos - person.getVehicleType().getLength() <= myPosition) {
        updateMovement(person, oldPos, newPos, person.getSpeed());
    }
}


void
MSInstantInductLoop::detectorUpdate(const SUMOTime /* step */) {
    if ((myDetectPersons & (int)PersonMode::WALK) != 0) {
        std::map<MSTransportable*, WalkingPosition> current;
        for (MSTransportable* person : myLane->getEdge().getPersons()) {
            if (person->getCurrentStage()->getStageType() != MSStageType::WALKING) {
                continue;
            }
            const MSLane* lane = person->getLane();
            if (lane == nullptr) {
                lane = getSidewalk<MSEdge, MSLane>(person->getEdge());
            }
            const auto previous = myWalkingPositions.find(person);
            if (lane != myLane) {
                // A model may map the person to a walking area before advancing the stage.
                if (lane != nullptr && lane->isWalkingArea() && previous != myWalkingPositions.end()) {
                    const WalkingPosition& walking = previous->second;
                    const bool forward = walking.direction == MSPModel::FORWARD;
                    const MSLane* from = forward ? myLane : lane;
                    const MSLane* to = forward ? lane : myLane;
                    const double boundary = forward ? myLane->getLength() : 0.;
                    if (from->getLinkTo(to) != nullptr
                            && std::abs(boundary - walking.position) <= SPEED2DIST(person->getSpeed()) + POSITION_EPS) {
                        notifyLeave(*person, boundary, NOTIFICATION_JUNCTION, lane);
                    }
                }
                continue;
            }
            if (!vehicleApplies(*person)) {
                continue;
            }
            const double pos = person->getPositionOnLane();
            const int previousDirection = previous == myWalkingPositions.end()
                                          ? person->getDirection() : previous->second.direction;
            const double oldPos = previous == myWalkingPositions.end()
                                  ? pos - previousDirection * SPEED2DIST(person->getSpeed()) : previous->second.position;
            const int direction = std::abs(pos - oldPos) > POSITION_EPS
                                  ? (pos > oldPos ? MSPModel::FORWARD : MSPModel::BACKWARD) : previousDirection;
            if (direction != previousDirection && myEntryTimes.erase(person) != 0) {
                write("leave", SIMTIME - TS, *person, person->getSpeed());
            }
            if (personApplies(*person, direction)) {
                updateWalkingMovement(*person, oldPos, pos, direction);
            }
            current.emplace(person, WalkingPosition{pos, direction});
        }
        for (const auto& previous : myWalkingPositions) {
            if (current.count(previous.first) == 0) {
                myEntryTimes.erase(previous.first);
            }
        }
        myWalkingPositions.swap(current);
    }

    // vehicles of different lanes may report in any order
    std::stable_sort(myEvents.begin(), myEvents.end(), [](const Event & a, const Event & b) {
        return a.time < b.time || (a.time == b.time && a.numericalID < b.numericalID);
    });
    for (const Event& e : myEvents) {
        myOutputDevice.openTag("instantOut").writeAttr(
            "id", getID()).writeAttr("time", toString(e.time)).writeAttr("state", e.state).writeAttr(
                "vehID", e.vehID).writeAttr("speed", toString(e.speed)).writeAttr(
                    "length", toString(e.length)).writeAttr(
                        "type", e.typeID);
        if (e.add != nullptr) {
            myOutputDevice.writeAttr(e.add, toString(e.addValue));
        }
        myOutputDevice.closeTag();
    }
    myEvents.clear();
}


bool
MSInstantInductLoop::notifyLeave(SUMOTrafficObject& veh, double /* lastPos */, MSMoveReminder::Notification reason, const MSLane* /* enteredLane */) {
    if (reason == MSMoveReminder::NOTIFICATION_JUNCTION && !veh.isPerson()) {
        // vehicle might have jumped over detector at the end of the lane. we need
        // one more notifyMove to register it
        return true;
    }
#ifdef HAVE_FOX
    ScopedLocker<> lock(myNotificationMutex, MSGlobals::gNumSimThreads > 1);
#endif
    if (veh.isPerson()) {
        MSTransportable& person = static_cast<MSTransportable&>(veh);
        const auto previous = myWalkingPositions.find(&person);
        if (previous != myWalkingPositions.end()) {
            const WalkingPosition& walking = previous->second;
            if ((reason == NOTIFICATION_JUNCTION || reason == NOTIFICATION_ARRIVED)
                    && personApplies(person, walking.direction)) {
                const double endPos = reason == NOTIFICATION_JUNCTION
                                      ? (walking.direction == MSPModel::FORWARD ? myLane->getLength() : 0.)
                                      : person.getCurrentStage()->getArrivalPos();
                updateWalkingMovement(person, walking.position, endPos, walking.direction);
            }
            myWalkingPositions.erase(previous);
        }
    }
    std::map<SUMOTrafficObject*, double>::iterator i = myEntryTimes.find(&veh);
    if (i != myEntryTimes.end()) {
        write("leave", SIMTIME, veh, veh.getSpeed());
        myEntryTimes.erase(i);
    }
    return false;
}


void
MSInstantInductLoop::clearState(SUMOTime /* step */) {
    myEntryTimes.clear();
    myWalkingPositions.clear();
    myRiderEntries.clear();
    myEvents.clear();
    myLastExitTime = -1;
}


void
MSInstantInductLoop::writeXMLDetectorProlog(OutputDevice& dev) const {
    dev.writeXMLHeader("instantE1", "instant_e1_file.xsd");
}


/****************************************************************************/
