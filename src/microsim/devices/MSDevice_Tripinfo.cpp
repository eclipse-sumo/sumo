/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2009-2026 German Aerospace Center (DLR) and others.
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
/// @file    MSDevice_Tripinfo.cpp
/// @author  Daniel Krajzewicz
/// @author  Laura Bieker
/// @author  Michael Behrisch
/// @author  Jakob Erdmann
/// @date    Fri, 30.01.2009
///
// A device which collects info on the vehicle trip
/****************************************************************************/
#include <config.h>

#include <microsim/MSGlobals.h>
#include <microsim/MSNet.h>
#include <microsim/MSLane.h>
#include <microsim/MSEdge.h>
#include <microsim/MSVehicle.h>
#include <microsim/transportables/MSTransportableControl.h>
#include <mesosim/MEVehicle.h>
#include <utils/options/OptionsCont.h>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/xml/SUMOSAXAttributes.h>
#include "MSDevice_Vehroutes.h"
#include "MSDevice_Tripinfo.h"

#define NOT_ARRIVED TIME2STEPS(-1)
#define STATE_EMPTY_LANE "NONE"


// ===========================================================================
// static members
// ===========================================================================
std::set<const MSDevice_Tripinfo*, ComparatorNumericalIdLess> MSDevice_Tripinfo::myPendingOutput;

MSDevice_Tripinfo::Statistics MSDevice_Tripinfo::myGlobalStats;
MSDevice_Tripinfo::Statistics MSDevice_Tripinfo::myIntervalStats;

// ===========================================================================
// method definitions
// ===========================================================================
// ---------------------------------------------------------------------------
// static initialisation methods
// ---------------------------------------------------------------------------
void
MSDevice_Tripinfo::insertOptions(OptionsCont& oc) {
    oc.addOptionSubTopic("Tripinfo Device");
    insertDefaultAssignmentOptions("tripinfo", "Tripinfo Device", oc);
}


void
MSDevice_Tripinfo::buildVehicleDevices(SUMOVehicle& v, std::vector<MSVehicleDevice*>& into) {
    OptionsCont& oc = OptionsCont::getOptions();
    const bool enableByOutputOption = oc.isSet("tripinfo-output") || oc.getBool("duration-log.statistics");
    if (equippedByDefaultAssignmentOptions(oc, "tripinfo", v, enableByOutputOption)) {
        MSDevice_Tripinfo* device = new MSDevice_Tripinfo(v, "tripinfo_" + v.getID());
        into.push_back(device);
        myPendingOutput.insert(device);
    }
}


// ---------------------------------------------------------------------------
// MSDevice_Tripinfo-methods
// ---------------------------------------------------------------------------
MSDevice_Tripinfo::MSDevice_Tripinfo(SUMOVehicle& holder, const std::string& id) :
    MSVehicleDevice(holder, id),
    myDepartLane(""),
    myDepartSpeed(-1),
    myDepartPosLat(0),
    myWaitingTime(0),
    myAmWaiting(false),
    myWaitingCount(0),
    myStoppingTime(0),
    myParkingStarted(-1),
    myArrivalTime(NOT_ARRIVED),
    myArrivalLane(""),
    myArrivalPos(-1),
    myArrivalPosLat(0.),
    myArrivalSpeed(-1),
    myArrivalReason(MSMoveReminder::NOTIFICATION_ARRIVED),
    myMesoTimeLoss(0),
    myRouteLength(0.) {
}


MSDevice_Tripinfo::~MSDevice_Tripinfo() {
    // ensure clean up for vaporized vehicles which do not generate output
    myPendingOutput.erase(this);
}

void
MSDevice_Tripinfo::cleanup() {
    myGlobalStats.reset();
    myIntervalStats.reset();
}


void
MSDevice_Tripinfo::resetIntervalStatistics() {
    myIntervalStats.reset();
}


void
MSDevice_Tripinfo::Statistics::addVehicle(const bool isBike, const double routeLength, const double speed,
        const SUMOTime duration, const SUMOTime waitingTime,
        const SUMOTime timeLoss, const SUMOTime departDelay) {
    if (isBike) {
        bikeCount++;
        totalBikeRouteLength += routeLength;
        totalBikeSpeed += speed;
        totalBikeDuration += duration;
        totalBikeWaitingTime += waitingTime;
        totalBikeTimeLoss += timeLoss;
        totalBikeDepartDelay += departDelay;
    } else {
        vehicleCount++;
        totalRouteLength += routeLength;
        totalSpeed += speed;
        totalDuration += duration;
        totalWaitingTime += waitingTime;
        totalTimeLoss += timeLoss;
        totalDepartDelay += departDelay;
    }
}


void
MSDevice_Tripinfo::Statistics::addPedestrian(const double walkLength, const SUMOTime walkDuration, const SUMOTime walkTimeLoss) {
    walkCount++;
    totalWalkRouteLength += walkLength;
    totalWalkDuration += walkDuration;
    totalWalkTimeLoss += walkTimeLoss;
}


void
MSDevice_Tripinfo::Statistics::addRideTransport(const bool isPerson, const double distance, const SUMOTime duration,
        const SUMOVehicleClass vClass, const std::string& line, const SUMOTime waitingTime) {
    const int index = isPerson ? 0 : 1;
    rideCount[index]++;
    if (duration > 0) {
        totalRideWaitingTime[index] += waitingTime;
        totalRideRouteLength[index] += distance;
        totalRideDuration[index] += duration;
        if (vClass == SVC_BICYCLE) {
            rideBikeCount[index]++;
        } else if (!line.empty()) {
            if (isRailway(vClass)) {
                rideRailCount[index]++;
            } else if (vClass == SVC_TAXI) {
                rideTaxiCount[index]++;
            } else {
                // some kind of road vehicle
                rideBusCount[index]++;
            }
        }
    } else {
        rideAbortCount[index]++;
    }
}

bool
MSDevice_Tripinfo::notifyIdle(SUMOTrafficObject& veh) {
    if (veh.isVehicle()) {
        myWaitingTime += DELTA_T;
        if (!myAmWaiting) {
            myWaitingCount++;
            myAmWaiting = true;
        }
    }
    return true;
}


bool
MSDevice_Tripinfo::notifyMove(SUMOTrafficObject& veh, double /*oldPos*/,
                              double /*newPos*/, double newSpeed) {
    if (veh.isStopped()) {
        if (newSpeed <= SUMO_const_haltingSpeed) {
            myStoppingTime += DELTA_T;
        }
    } else if (newSpeed <= SUMO_const_haltingSpeed && lowAcceleration(veh)) {
        myWaitingTime += DELTA_T;
        if (!myAmWaiting) {
            myWaitingCount++;
            myAmWaiting = true;
        }
    } else {
        myAmWaiting = false;
    }
    return true;
}


bool
MSDevice_Tripinfo::lowAcceleration(const SUMOTrafficObject& veh) {
    if (MSGlobals::gUseMesoSim) {
        // acceleration is not modelled
        return false;
    } else {
        const MSVehicle& v = dynamic_cast<const MSVehicle&>(veh);
        return v.getAcceleration() <= v.accelThresholdForWaiting();
    }
}


void
MSDevice_Tripinfo::notifyMoveInternal(const SUMOTrafficObject& veh,
                                      const double /* frontOnLane */,
                                      const double timeOnLane,
                                      const double /* meanSpeedFrontOnLane */,
                                      const double meanSpeedVehicleOnLane,
                                      const double /* travelledDistanceFrontOnLane */,
                                      const double /* travelledDistanceVehicleOnLane */,
                                      const double /* meanLengthOnLane */) {

    // called by meso
    const double vmax = veh.getEdge()->getVehicleMaxSpeed(&veh);
    if (vmax > 0) {
        myMesoTimeLoss += TIME2STEPS(timeOnLane * (vmax - meanSpeedVehicleOnLane) / vmax);
    }
    myWaitingTime += veh.getWaitingTime();
    if (veh.getWaitingTime() >= TIME2STEPS(1)) {
        // waiting counts the time spent waiting to enter the next link (when it's occupied).
        myWaitingCount++;
    }
}


void
MSDevice_Tripinfo::recordMesoParkingTimeLoss(SUMOTime waitingTime) {
    myMesoTimeLoss += waitingTime;
    myWaitingTime += waitingTime;
    myWaitingCount++;
}

void
MSDevice_Tripinfo::updateParkingStopTime() {
    if (myParkingStarted >= 0) {
        myStoppingTime += (MSNet::getInstance()->getCurrentTimeStep() - myParkingStarted);
        myParkingStarted = -1;
    }
}

bool
MSDevice_Tripinfo::notifyEnter(SUMOTrafficObject& veh, MSMoveReminder::Notification reason, const MSLane* /* enteredLane */) {
    if (reason == MSMoveReminder::NOTIFICATION_DEPARTED) {
        if (!MSGlobals::gUseMesoSim) {
            myDepartLane = static_cast<MSVehicle&>(veh).getLane()->getID();
            myDepartPosLat = static_cast<MSVehicle&>(veh).getLateralPositionOnLane();
        } else {
            myDepartLane = veh.getEdge()->getFirstAllowed(veh.getVClass(), true)->getID();
        }
        myDepartSpeed = veh.getSpeed();
        myRouteLength = -veh.getPositionOnLane();
    } else if (reason == MSMoveReminder::NOTIFICATION_PARKING) {
        // notifyMove is not called while parking
        // @note insertion delay when resuming after parking is included
        updateParkingStopTime();
    }
    return true;
}


bool
MSDevice_Tripinfo::notifyLeave(SUMOTrafficObject& veh, double /*lastPos*/,
                               MSMoveReminder::Notification reason, const MSLane* /* enteredLane */) {
    if (reason >= MSMoveReminder::NOTIFICATION_ARRIVED) {
        myArrivalTime = MSNet::getInstance()->getCurrentTimeStep();
        myArrivalReason = reason;
        if (!MSGlobals::gUseMesoSim) {
            myArrivalLane = static_cast<MSVehicle&>(veh).getLane()->getID();
            myArrivalPosLat = static_cast<MSVehicle&>(veh).getLateralPositionOnLane();
        } else {
            myArrivalLane = veh.getEdge()->getFirstAllowed(veh.getVClass(), true)->getID();
        }
        // @note vehicle may have moved past its arrivalPos during the last step
        // due to non-zero arrivalspeed but we consider it as arrived at the desired position
        // However, vaporization may happen anywhere (via TraCI)
        if (reason > MSMoveReminder::NOTIFICATION_TELEPORT_CONTINUATION_ARRIVED) {
            // vaporized
            myArrivalPos = veh.getPositionOnLane();
        } else {
            myArrivalPos = myHolder.getArrivalPos();
        }
        myArrivalSpeed = veh.getSpeed();
        updateParkingStopTime();
    } else if (reason == MSMoveReminder::NOTIFICATION_PARKING) {
        myParkingStarted = MSNet::getInstance()->getCurrentTimeStep();
    } else if (reason == NOTIFICATION_JUNCTION
               || reason == NOTIFICATION_TELEPORT
               || reason == NOTIFICATION_TELEPORT_CONTINUATION) {
        if (MSGlobals::gUseMesoSim) {
            myRouteLength += myHolder.getCurrentEdge()->getLength();
        } else {
            const MSLane* lane = static_cast<MSVehicle&>(veh).getLane();
            if (lane != nullptr) {
                myRouteLength += lane->getLength();
            }
        }
    }
    return true;
}


void
MSDevice_Tripinfo::generateOutput(OutputDevice* tripinfoOut) const {
    const SUMOTime timeLoss = MSGlobals::gUseMesoSim ? myMesoTimeLoss : static_cast<MSVehicle&>(myHolder).getTimeLoss();
    const double routeLength = myRouteLength + (myArrivalTime == NOT_ARRIVED ? myHolder.getPositionOnLane() : myArrivalPos);
    SUMOTime duration = 0;
    if (myHolder.hasDeparted()) {
        duration = (myArrivalTime == NOT_ARRIVED ? SIMSTEP : myArrivalTime) - myHolder.getDeparture();
        const SUMOTime drivingDuration = duration - myStoppingTime;
        const double speed = drivingDuration > 0 ? routeLength / STEPS2TIME(drivingDuration) : 0;
        const bool isBike = myHolder.getVClass() == SVC_BICYCLE;
        myGlobalStats.addVehicle(isBike, routeLength, speed, duration, myWaitingTime, timeLoss, myHolder.getDepartDelay());
        myIntervalStats.addVehicle(isBike, routeLength, speed, duration, myWaitingTime, timeLoss, myHolder.getDepartDelay());
    }

    myPendingOutput.erase(this);
    if (tripinfoOut == nullptr) {
        return;
    }
    // write
    OutputDevice& os = *tripinfoOut;
    os.openTag("tripinfo").writeAttr("id", myHolder.getID());
    os.writeAttr("depart", myHolder.hasDeparted() ? time2string(myHolder.getDeparture()) : "-1");
    os.writeAttr("departLane", myDepartLane);
    os.writeAttr("departPos", myHolder.getDepartPos());
    if (MSGlobals::gLateralResolution > 0) {
        os.writeAttr("departPosLat", myDepartPosLat);
    }
    os.writeAttr("departSpeed", myDepartSpeed);
    SUMOTime departDelay = myHolder.getDepartDelay();
    const SUMOVehicleParameter& param = myHolder.getParameter();
    if (!myHolder.hasDeparted()) {
        assert(param.depart <= SIMSTEP || param.departProcedure != DepartDefinition::GIVEN);
        departDelay = SIMSTEP - param.depart;
    }
    os.writeAttr("departDelay", time2string(departDelay));
    os.writeAttr("arrival", time2string(myArrivalTime));
    os.writeAttr("arrivalLane", myArrivalLane);
    os.writeAttr("arrivalPos", myArrivalPos);
    if (MSGlobals::gLateralResolution > 0) {
        os.writeAttr("arrivalPosLat", myArrivalPosLat);
    }
    os.writeAttr("arrivalSpeed", myArrivalSpeed);
    os.writeAttr("duration", time2string(duration));
    os.writeAttr("routeLength", routeLength);
    os.writeAttr(SUMO_ATTR_WAITINGTIME, time2string(myWaitingTime));
    os.writeAttr(SUMO_ATTR_WAITINGCOUNT, myWaitingCount);
    os.writeAttr(SUMO_ATTR_STOPTIME, time2string(myStoppingTime));
    os.writeAttr(SUMO_ATTR_TIMELOSS, time2string(timeLoss));
    os.writeAttr("rerouteNo", myHolder.getNumberReroutes());
    os.writeAttr("devices", toString(myHolder.getDevices()));
    os.writeAttr("vType", myHolder.getVehicleType().getID());
    os.writeAttr("speedFactor", myHolder.getChosenSpeedFactor());
    std::string vaporized;
    switch (myArrivalReason) {
        case MSMoveReminder::NOTIFICATION_VAPORIZED_CALIBRATOR:
            vaporized = "calibrator";
            break;
        case MSMoveReminder::NOTIFICATION_VAPORIZED_GUI:
            vaporized = "gui";
            break;
        case MSMoveReminder::NOTIFICATION_VAPORIZED_COLLISION:
            vaporized = "collision";
            break;
        case MSMoveReminder::NOTIFICATION_VAPORIZED_VAPORIZER:
            vaporized = "vaporizer";
            break;
        case MSMoveReminder::NOTIFICATION_VAPORIZED_TRACI:
            vaporized = "traci";
            break;
        case MSMoveReminder::NOTIFICATION_TELEPORT_ARRIVED:
        case MSMoveReminder::NOTIFICATION_TELEPORT_CONTINUATION_ARRIVED:
            vaporized = "teleport";
            break;
        default:
            if (myHolder.getEdge() == myHolder.getRoute().getLastEdge() ||
                    (param.arrivalEdge >= 0 && myHolder.getRoutePosition() >= param.arrivalEdge)) {
                vaporized = "";
            } else {
                vaporized = "end";
            }
            break;
    }
    os.writeAttr("vaporized", vaporized);
    // cannot close tag because emission device output might follow
}


void
MSDevice_Tripinfo::generateOutputForUnfinished() {
    MSNet* net = MSNet::getInstance();
    OutputDevice* tripinfoOut = (OptionsCont::getOptions().isSet("tripinfo-output") ?
                                 &OptionsCont::getDeviceByOption("tripinfo-output") : nullptr);
    myGlobalStats.waitingDepartDelay = 0;
    myGlobalStats.undepartedVehicleCount = 0;
    myIntervalStats.waitingDepartDelay = 0;
    myIntervalStats.undepartedVehicleCount = 0;
    const bool writeUndeparted = OptionsCont::getOptions().getBool("tripinfo-output.write-undeparted");
    const SUMOTime t = net->getCurrentTimeStep();
    while (myPendingOutput.size() > 0) {
        const MSDevice_Tripinfo* d = *myPendingOutput.begin();
        const bool departed = d->myHolder.hasDeparted();
        const bool departDelayed = d->myHolder.getParameter().depart <= t;
        if (!departed && departDelayed) {
            const SUMOTime delay = t - d->myHolder.getParameter().depart;
            myGlobalStats.undepartedVehicleCount++;
            myGlobalStats.waitingDepartDelay += delay;
            myIntervalStats.undepartedVehicleCount++;
            myIntervalStats.waitingDepartDelay += delay;
        }
        if (departed || (writeUndeparted && departDelayed)) {
            const_cast<MSDevice_Tripinfo*>(d)->updateParkingStopTime();
            d->generateOutput(tripinfoOut);
            if (tripinfoOut != nullptr) {
                for (MSVehicleDevice* const dev : d->myHolder.getDevices()) {
                    if (typeid(*dev) == typeid(MSDevice_Tripinfo) || typeid(*dev) == typeid(MSDevice_Vehroutes)) {
                        // tripinfo is special and vehroute has its own write-unfinished option
                        continue;
                    }
                    dev->generateOutput(tripinfoOut);
                }
                OptionsCont::getDeviceByOption("tripinfo-output").closeTag();
            }
        } else {
            myPendingOutput.erase(d);
        }
    }
    // unfinished persons
    if (net->hasPersons()) {
        net->getPersonControl().eraseAll();
    }

}


void
MSDevice_Tripinfo::addPedestrianData(double walkLength, SUMOTime walkDuration, SUMOTime walkTimeLoss) {
    myGlobalStats.addPedestrian(walkLength, walkDuration, walkTimeLoss);
    myIntervalStats.addPedestrian(walkLength, walkDuration, walkTimeLoss);
}


void
MSDevice_Tripinfo::addRideTransportData(const bool isPerson, const double distance, const SUMOTime duration,
                                        const SUMOVehicleClass vClass, const std::string& line, const SUMOTime waitingTime) {
    myGlobalStats.addRideTransport(isPerson, distance, duration, vClass, line, waitingTime);
    myIntervalStats.addRideTransport(isPerson, distance, duration, vClass, line, waitingTime);
}


std::string
MSDevice_Tripinfo::printStatistics(const bool interval) {
    const Statistics& stats = interval ? myIntervalStats : myGlobalStats;
    std::ostringstream msg;
    msg.setf(msg.fixed);
    msg.precision(gPrecision);
    if (stats.bikeCount == 0 || stats.vehicleCount > 0) {
        msg << "Statistics (avg of " << stats.vehicleCount << "):\n";
        msg << " RouteLength: " << stats.getAvgRouteLength() << "\n"
            << " Speed: " << stats.getAvgTripSpeed() << "\n"
            << " Duration: " << stats.getAvgDuration() << "\n"
            << " WaitingTime: " << stats.getAvgWaitingTime() << "\n"
            << " TimeLoss: " << stats.getAvgTimeLoss() << "\n"
            << " DepartDelay: " << stats.getAvgDepartDelay() << "\n";
    }
    if (stats.bikeCount > 0) {
        msg << "Bike Statistics (avg of " << stats.bikeCount << "):\n"
            << " RouteLength: " << stats.getAvgBikeRouteLength() << "\n"
            << " Speed: " << stats.getAvgBikeTripSpeed() << "\n"
            << " Duration: " << stats.getAvgBikeDuration() << "\n"
            << " WaitingTime: " << stats.getAvgBikeWaitingTime() << "\n"
            << " TimeLoss: " << stats.getAvgBikeTimeLoss() << "\n"
            << " DepartDelay: " << stats.getAvgBikeDepartDelay() << "\n";
        if (stats.vehicleCount > 0 && stats.waitingDepartDelay >= 0) {
            msg << "Statistics (avg of " << (stats.vehicleCount + stats.bikeCount) << "):\n";
        }
    }
    if (stats.waitingDepartDelay >= 0) {
        msg << " DepartDelayWaiting: " << stats.getAvgDepartDelayWaiting() << "\n";
    }
    if (stats.walkCount > 0) {
        msg << "Pedestrian Statistics (avg of " << stats.walkCount << " walks):\n"
            << " RouteLength: " << stats.getAvgWalkRouteLength() << "\n"
            << " Duration: " << stats.getAvgWalkDuration() << "\n"
            << " TimeLoss: " << stats.getAvgWalkTimeLoss() << "\n";
    }
    printRideStatistics(msg, "Ride", "rides", 0, stats);
    printRideStatistics(msg, "Transport", "transports", 1, stats);
    return msg.str();
}

void
MSDevice_Tripinfo::printRideStatistics(std::ostringstream& msg, const std::string& category, const std::string& modeName, const int index, const Statistics& stats) {
    if (stats.rideCount[index] > 0) {
        msg << category << " Statistics (avg of " << stats.rideCount[index] << " " << modeName << "):\n";
        msg << " WaitingTime: " << STEPS2TIME(stats.totalRideWaitingTime[index] / stats.rideCount[index]) << "\n";
        msg << " RouteLength: " << stats.totalRideRouteLength[index] / stats.rideCount[index] << "\n";
        msg << " Duration: " << STEPS2TIME(stats.totalRideDuration[index] / stats.rideCount[index]) << "\n";
        if (stats.rideBusCount[index] > 0) {
            msg << " Bus: " << stats.rideBusCount[index] << "\n";
        }
        if (stats.rideRailCount[index] > 0) {
            msg << " Train: " << stats.rideRailCount[index] << "\n";
        }
        if (stats.rideTaxiCount[index] > 0) {
            msg << " Taxi: " << stats.rideTaxiCount[index] << "\n";
        }
        if (stats.rideBikeCount[index] > 0) {
            msg << " Bike: " << stats.rideBikeCount[index] << "\n";
        }
        if (stats.rideAbortCount[index] > 0) {
            msg << " Aborted: " << stats.rideAbortCount[index] << "\n";
        }
    }

}


void
MSDevice_Tripinfo::writeStatistics(OutputDevice& od) {
    od.setPrecision(gPrecision);
    od.openTag("vehicleTripStatistics");
    od.writeAttr("count", myGlobalStats.vehicleCount);
    od.writeAttr("routeLength", getAvgRouteLength());
    od.writeAttr("speed", getAvgTripSpeed());
    od.writeAttr("duration", getAvgDuration());
    od.writeAttr("waitingTime", getAvgWaitingTime());
    od.writeAttr("timeLoss", getAvgTimeLoss());
    od.writeAttr("departDelay", getAvgDepartDelay());
    od.writeAttr("departDelayWaiting", getAvgDepartDelayWaiting());
    od.writeAttr("totalTravelTime", time2string(myGlobalStats.totalDuration));
    od.writeAttr("totalDepartDelay", time2string(TIME2STEPS(getTotalDepartDelay() + getTotalBikeDepartDelay())));
    od.closeTag();
    if (myGlobalStats.bikeCount > 0) {
        od.openTag("bikeTripStatistics");
        od.writeAttr("count", myGlobalStats.bikeCount);
        od.writeAttr("routeLength", getAvgBikeRouteLength());
        od.writeAttr("speed", getAvgBikeTripSpeed());
        od.writeAttr("duration", getAvgBikeDuration());
        od.writeAttr("waitingTime", getAvgBikeWaitingTime());
        od.writeAttr("timeLoss", getAvgBikeTimeLoss());
        od.writeAttr("departDelay", getAvgBikeDepartDelay());
        od.writeAttr("totalTravelTime", time2string(myGlobalStats.totalBikeDuration));
        od.closeTag();
    }
    od.openTag("pedestrianStatistics");
    od.writeAttr("number", myGlobalStats.walkCount);
    od.writeAttr("routeLength", getAvgWalkRouteLength());
    od.writeAttr("duration", getAvgWalkDuration());
    od.writeAttr("timeLoss", getAvgWalkTimeLoss());
    od.closeTag();
    writeRideStatistics(od, "rideStatistics", 0);
    writeRideStatistics(od, "transportStatistics", 1);
}

void
MSDevice_Tripinfo::writeRideStatistics(OutputDevice& od, const std::string& category, const int index) {
    od.openTag(category);
    od.writeAttr("number", myGlobalStats.rideCount[index]);
    if (myGlobalStats.rideCount[index] > 0) {
        od.writeAttr("waitingTime", STEPS2TIME(myGlobalStats.totalRideWaitingTime[index] / myGlobalStats.rideCount[index]));
        od.writeAttr("routeLength", myGlobalStats.totalRideRouteLength[index] / myGlobalStats.rideCount[index]);
        od.writeAttr("duration", STEPS2TIME(myGlobalStats.totalRideDuration[index] / myGlobalStats.rideCount[index]));
        od.writeAttr("bus", myGlobalStats.rideBusCount[index]);
        od.writeAttr("train", myGlobalStats.rideRailCount[index]);
        od.writeAttr("taxi", myGlobalStats.rideTaxiCount[index]);
        od.writeAttr("bike", myGlobalStats.rideBikeCount[index]);
        od.writeAttr("aborted", myGlobalStats.rideAbortCount[index]);
    }
    od.closeTag();
}


double
MSDevice_Tripinfo::Statistics::getAvgRouteLength() const {
    return vehicleCount > 0 ? totalRouteLength / vehicleCount : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgTripSpeed() const {
    return vehicleCount > 0 ? totalSpeed / vehicleCount : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgDuration() const {
    return vehicleCount > 0 ? STEPS2TIME(totalDuration / vehicleCount) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgWaitingTime() const {
    return vehicleCount > 0 ? STEPS2TIME(totalWaitingTime / vehicleCount) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgTimeLoss() const {
    return vehicleCount > 0 ? STEPS2TIME(totalTimeLoss / vehicleCount) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgDepartDelay() const {
    return vehicleCount > 0 ? STEPS2TIME(totalDepartDelay / vehicleCount) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgDepartDelayWaiting() const {
    return waitingDepartDelay >= 0 ? STEPS2TIME(waitingDepartDelay / MAX2(1, undepartedVehicleCount)) : -1;
}

double
MSDevice_Tripinfo::Statistics::getTotalDepartDelay() const {
    return STEPS2TIME(totalDepartDelay + MAX2((SUMOTime)0, waitingDepartDelay));
}

double
MSDevice_Tripinfo::Statistics::getAvgBikeRouteLength() const {
    return bikeCount > 0 ? totalBikeRouteLength / bikeCount : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgBikeTripSpeed() const {
    return bikeCount > 0 ? totalBikeSpeed / bikeCount : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgBikeDuration() const {
    return bikeCount > 0 ? STEPS2TIME(totalBikeDuration / bikeCount) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgBikeWaitingTime() const {
    return bikeCount > 0 ? STEPS2TIME(totalBikeWaitingTime / bikeCount) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgBikeTimeLoss() const {
    return bikeCount > 0 ? STEPS2TIME(totalBikeTimeLoss / bikeCount) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgBikeDepartDelay() const {
    return bikeCount > 0 ? STEPS2TIME(totalBikeDepartDelay / bikeCount) : 0;
}

double
MSDevice_Tripinfo::Statistics::getTotalBikeDepartDelay() const {
    return STEPS2TIME(totalBikeDepartDelay);
}

double
MSDevice_Tripinfo::Statistics::getAvgWalkRouteLength() const {
    return walkCount > 0 ? totalWalkRouteLength / walkCount : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgWalkDuration() const {
    return walkCount > 0 ? STEPS2TIME(totalWalkDuration / walkCount) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgWalkTimeLoss() const {
    return walkCount > 0 ? STEPS2TIME(totalWalkTimeLoss / walkCount) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgRideDuration() const {
    return rideCount[0] > 0 ? STEPS2TIME(totalRideDuration[0] / rideCount[0]) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgRideWaitingTime() const {
    return rideCount[0] > 0 ? STEPS2TIME(totalRideWaitingTime[0] / rideCount[0]) : 0;
}

double
MSDevice_Tripinfo::Statistics::getAvgRideRouteLength() const {
    return rideCount[0] > 0 ? totalRideRouteLength[0] / rideCount[0] : 0;
}


double
MSDevice_Tripinfo::getAvgRouteLength() {
    return myGlobalStats.getAvgRouteLength();
}

double
MSDevice_Tripinfo::getAvgTripSpeed() {
    return myGlobalStats.getAvgTripSpeed();
}

double
MSDevice_Tripinfo::getAvgDuration() {
    return myGlobalStats.getAvgDuration();
}

double
MSDevice_Tripinfo::getAvgWaitingTime() {
    return myGlobalStats.getAvgWaitingTime();
}

double
MSDevice_Tripinfo::getAvgTimeLoss() {
    return myGlobalStats.getAvgTimeLoss();
}

double
MSDevice_Tripinfo::getAvgDepartDelay() {
    return myGlobalStats.getAvgDepartDelay();
}

double
MSDevice_Tripinfo::getAvgDepartDelayWaiting() {
    return myGlobalStats.getAvgDepartDelayWaiting();
}

double
MSDevice_Tripinfo::getTotalDepartDelay() {
    return myGlobalStats.getTotalDepartDelay();
}

double
MSDevice_Tripinfo::getAvgBikeRouteLength() {
    return myGlobalStats.getAvgBikeRouteLength();
}

double
MSDevice_Tripinfo::getAvgBikeTripSpeed() {
    return myGlobalStats.getAvgBikeTripSpeed();
}

double
MSDevice_Tripinfo::getAvgBikeDuration() {
    return myGlobalStats.getAvgBikeDuration();
}

double
MSDevice_Tripinfo::getAvgBikeWaitingTime() {
    return myGlobalStats.getAvgBikeWaitingTime();
}

double
MSDevice_Tripinfo::getAvgBikeTimeLoss() {
    return myGlobalStats.getAvgBikeTimeLoss();
}

double
MSDevice_Tripinfo::getAvgBikeDepartDelay() {
    return myGlobalStats.getAvgBikeDepartDelay();
}

double
MSDevice_Tripinfo::getTotalBikeDepartDelay() {
    return myGlobalStats.getTotalBikeDepartDelay();
}

double
MSDevice_Tripinfo::getAvgWalkRouteLength() {
    return myGlobalStats.getAvgWalkRouteLength();
}

double
MSDevice_Tripinfo::getAvgWalkDuration() {
    return myGlobalStats.getAvgWalkDuration();
}

double
MSDevice_Tripinfo::getAvgWalkTimeLoss() {
    return myGlobalStats.getAvgWalkTimeLoss();
}

double
MSDevice_Tripinfo::getAvgRideDuration() {
    return myGlobalStats.getAvgRideDuration();
}

double
MSDevice_Tripinfo::getAvgRideWaitingTime() {
    return myGlobalStats.getAvgRideWaitingTime();
}

double
MSDevice_Tripinfo::getAvgRideRouteLength() {
    return myGlobalStats.getAvgRideRouteLength();
}


std::string
MSDevice_Tripinfo::getParameter(const std::string& key) const {
    if (key == toString(SUMO_ATTR_WAITINGTIME)) {
        return toString(STEPS2TIME(myWaitingTime));
    } else if (key == toString(SUMO_ATTR_WAITINGCOUNT)) {
        return toString(myWaitingCount);
    } else if (key == toString(SUMO_ATTR_STOPTIME)) {
        return toString(STEPS2TIME(myStoppingTime));
    } else if (key == toString(SUMO_ATTR_ARRIVALTIME)) {
        return toString(STEPS2TIME(myArrivalTime));
    } else if (key == toString(SUMO_ATTR_ARRIVALLANE)) {
        return toString(myArrivalLane);
    } else if (key == toString(SUMO_ATTR_ARRIVALPOS)) {
        return toString(myArrivalPos);
    } else if (key == toString(SUMO_ATTR_ARRIVALPOS_LAT)) {
        return toString(myArrivalPosLat);
    } else if (key == toString(SUMO_ATTR_ARRIVALSPEED)) {
        return toString(myArrivalSpeed);
    } else if (key == "depart") {
        return toString(STEPS2TIME(myHolder.hasDeparted() ? myHolder.getDeparture() : myHolder.getParameter().depart));
    } else if (key == "departLane") {
        return myDepartLane;
    } else if (key == "departPos") {
        return toString(myHolder.getDepartPos());
    } else if (key == "departSpeed") {
        return toString(myDepartSpeed);
    } else if (key == "departDelay") {
        SUMOTime departDelay = myHolder.getDepartDelay();
        if (!myHolder.hasDeparted()) {
            departDelay = SIMSTEP - myHolder.getParameter().depart;
        }
        return toString(STEPS2TIME(departDelay));
    } else if (key == "duration") {
        if (!myHolder.hasDeparted()) {
            return "0";
        }
        const SUMOTime end = (myArrivalTime != NOT_ARRIVED) ? myArrivalTime : SIMSTEP;
        return toString(STEPS2TIME(end - myHolder.getDeparture()));
    } else if (key == "rerouteNo") {
        return toString(myHolder.getNumberReroutes());
    }
    throw InvalidArgument("Parameter '" + key + "' is not supported for device of type '" + deviceName() + "'");
}


std::string
MSDevice_Tripinfo::getGlobalParameter(const std::string& prefixedKey) {
    std::string key = prefixedKey; // by default, assume vehicleTripStatistics;
    const std::string err = "Parameter '" + prefixedKey + "' is not supported for device of type 'tripinfo'";
    if (StringUtils::startsWith(key, "vehicleTripStatistics.")) {
        key = prefixedKey.substr(22);
    } else if (StringUtils::startsWith(key, "bikeTripStatistics.")) {
        key = prefixedKey.substr(19);
        if (key == toString(SUMO_ATTR_COUNT)) {
            return toString(myGlobalStats.bikeCount);
        } else if (key == "routeLength") {
            return toString(getAvgBikeRouteLength());
        } else if (key == toString(SUMO_ATTR_SPEED)) {
            return toString(getAvgBikeTripSpeed());
        } else if (key == toString(SUMO_ATTR_DURATION)) {
            return toString(getAvgBikeDuration());
        } else if (key == toString(SUMO_ATTR_WAITINGTIME)) {
            return toString(getAvgBikeWaitingTime());
        } else if (key == toString(SUMO_ATTR_TIMELOSS)) {
            return toString(getAvgBikeTimeLoss());
        } else if (key == "departDelay") {
            return toString(getAvgBikeDepartDelay());
        } else if (key == "totalTravelTime") {
            // avoid human readable output
            return toString(STEPS2TIME((myGlobalStats.totalBikeDuration)));
        }
        throw InvalidArgument(err);

    } else if (StringUtils::startsWith(key, "pedestrianStatistics.")) {
        key = prefixedKey.substr(21);
        if (key == toString(SUMO_ATTR_NUMBER) || key == toString(SUMO_ATTR_COUNT)) {
            return toString(myGlobalStats.walkCount);
        } else if (key == "routeLength") {
            return toString(getAvgWalkRouteLength());
        } else if (key == toString(SUMO_ATTR_DURATION)) {
            return toString(getAvgWalkDuration());
        } else if (key == toString(SUMO_ATTR_TIMELOSS)) {
            return toString(getAvgWalkTimeLoss());
        }
        throw InvalidArgument(err);

    } else if (StringUtils::startsWith(key, "rideStatistics.") ||
               StringUtils::startsWith(key, "transportStatistics.")) {
        int index = 0;
        if (StringUtils::startsWith(key, "rideStatistics.")) {
            key = prefixedKey.substr(15);
        } else {
            index = 1;
            key = prefixedKey.substr(20);
        }
        if (key == toString(SUMO_ATTR_NUMBER) || key == toString(SUMO_ATTR_COUNT)) {
            return toString(myGlobalStats.rideCount[index]);
        } else if (key == toString(SUMO_ATTR_WAITINGTIME)) {
            return toString(STEPS2TIME(myGlobalStats.totalRideWaitingTime[index] / MAX2(1, myGlobalStats.rideCount[index])));
        } else if (key == "routeLength") {
            return toString(myGlobalStats.totalRideRouteLength[index] / MAX2(1, myGlobalStats.rideCount[index]));
        } else if (key == toString(SUMO_ATTR_DURATION)) {
            return toString(myGlobalStats.totalRideRouteLength[index] / MAX2(1, myGlobalStats.rideCount[index]));
        } else if (key == "bus") {
            return toString(myGlobalStats.rideBusCount[index]);
        } else if (key == "train") {
            return toString(myGlobalStats.rideRailCount[index]);
        } else if (key == "taxi") {
            return toString(myGlobalStats.rideTaxiCount[index]);
        } else if (key == "bike") {
            return toString(myGlobalStats.rideBikeCount[index]);
        } else if (key == "aborted") {
            return toString(myGlobalStats.rideAbortCount[index]);
        }
        throw InvalidArgument(err);
    }
    // vehicleTripStatistics
    if (key == toString(SUMO_ATTR_COUNT)) {
        return toString(myGlobalStats.vehicleCount);
    } else if (key == "routeLength") {
        return toString(getAvgRouteLength());
    } else if (key == toString(SUMO_ATTR_SPEED)) {
        return toString(getAvgTripSpeed());
    } else if (key == toString(SUMO_ATTR_DURATION)) {
        return toString(getAvgDuration());
    } else if (key == toString(SUMO_ATTR_WAITINGTIME)) {
        return toString(getAvgWaitingTime());
    } else if (key == toString(SUMO_ATTR_TIMELOSS)) {
        return toString(getAvgTimeLoss());
    } else if (key == "departDelay") {
        return toString(getAvgDepartDelay());
    } else if (key == "departDelayWaiting") {
        return toString(getAvgDepartDelayWaiting());
    } else if (key == "totalTravelTime") {
        // avoid human readable output
        return toString(STEPS2TIME((myGlobalStats.totalDuration)));
    } else if (key == "totalDepartDelay") {
        return toString(getTotalDepartDelay());
    }
    throw InvalidArgument(err);
}


void
MSDevice_Tripinfo::saveState(OutputDevice& out) const {
    // always write device id to replicate stochastic assignment
    out.openTag(SUMO_TAG_DEVICE);
    out.writeAttr(SUMO_ATTR_ID, getID());
    if (myHolder.hasDeparted()) {
        std::ostringstream internals;
        internals << std::fixed << std::setprecision(gPrecision);
        // the depart lane is empty if the device was added when loading state
        internals << (myDepartLane == "" ? STATE_EMPTY_LANE : myDepartLane) << " ";
        if (!MSGlobals::gUseMesoSim) {
            internals << myDepartPosLat << " ";
        }
        std::string state_arrivalLane = myArrivalLane == "" ? STATE_EMPTY_LANE : myArrivalLane;
        internals << myDepartSpeed << " " << myRouteLength << " " << myWaitingTime << " " << myAmWaiting << " " << myWaitingCount << " ";
        internals << myStoppingTime << " " << myParkingStarted << " ";
        internals << myArrivalTime << " " << state_arrivalLane << " " << myArrivalPos << " " << myArrivalPosLat << " " << myArrivalSpeed;
        if (MSGlobals::gUseMesoSim) {
            internals << " " << myMesoTimeLoss;
        }
        out.writeAttr(SUMO_ATTR_STATE, internals.str());
    }
    out.closeTag();
}


void
MSDevice_Tripinfo::loadState(const SUMOSAXAttributes& attrs) {
    if (attrs.hasAttribute(SUMO_ATTR_STATE)) {
        std::istringstream bis(attrs.getString(SUMO_ATTR_STATE));
        bis >> myDepartLane;
        if (!MSGlobals::gUseMesoSim) {
            bis >> myDepartPosLat;
        }
        bis >> myDepartSpeed >> myRouteLength >> myWaitingTime >> myAmWaiting >> myWaitingCount;
        bis >> myStoppingTime >> myParkingStarted;
        bis >> myArrivalTime >> myArrivalLane >> myArrivalPos >> myArrivalPosLat >> myArrivalSpeed;
        if (MSGlobals::gUseMesoSim) {
            bis >> myMesoTimeLoss;
        }
        if (myDepartLane == STATE_EMPTY_LANE) {
            myDepartLane = "";
        }
        if (myArrivalLane == STATE_EMPTY_LANE) {
            myArrivalLane = "";
        }
    }
}


/****************************************************************************/
