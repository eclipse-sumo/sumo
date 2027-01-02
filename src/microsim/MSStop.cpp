/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2005-2026 German Aerospace Center (DLR) and others.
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
/// @file    MSStop.cpp
/// @author  Daniel Krajzewicz
/// @author  Michael Behrisch
/// @date    Mon, 13.12.2005
///
// A lane area vehicles can halt at
/****************************************************************************/
#include <config.h>

#include <utils/common/StringUtils.h>
#include <utils/sysframe/XMLHelpers.h>
#include <mesosim/MESegment.h>
#include <mesosim/MELoop.h>
#include "MSLane.h"
#include "MSEdge.h"
#include "MSNet.h"
#include "MSParkingArea.h"
#include "MSStoppingPlace.h"
#include "MSRouteHandler.h"
#include "MSStop.h"

// ===========================================================================
// method definitions
// ===========================================================================

double
MSStop::getEndPos(const SUMOVehicle& veh) const {
    const double brakePos = veh.getEdge() == getEdge() ? veh.getPositionOnLane() + veh.getBrakeGap() : 0;
    if ((pars.parametersSet & STOP_END_SET) != 0) {
        return pars.endPos;
    } else if (busstop != nullptr) {
        return busstop->getLastFreePos(veh, brakePos);
    } else if (containerstop != nullptr) {
        return containerstop->getLastFreePos(veh, brakePos);
    } else if (parkingarea != nullptr) {
        return parkingarea->getLastFreePos(veh, brakePos);
    } else if (chargingStation != nullptr) {
        return chargingStation->getLastFreePos(veh);
    } else if (overheadWireSegment != nullptr) {
        return overheadWireSegment->getLastFreePos(veh);
    }
    return pars.endPos;
}

const MSEdge*
MSStop::getEdge() const {
    if (lane != nullptr) {
        return &lane->getEdge();
    } else if (segment != nullptr) {
        return &segment->getEdge();
    }
    return nullptr;
}

double
MSStop::getReachedThreshold() const {
    return isOpposite ? lane->getOppositePos(pars.endPos) - (pars.endPos - pars.startPos) : pars.startPos;
}

std::string
MSStop::getDescription(bool nameOnly) const {
    std::string result;
    if (parkingarea != nullptr) {
        if (nameOnly) {
            return parkingarea->getID();
        }
        result = "parkingArea:" + parkingarea->getID();
    } else if (containerstop != nullptr) {
        if (nameOnly) {
            return containerstop->getID();
        }
        result = "containerStop:" + containerstop->getID();
    } else if (busstop != nullptr) {
        if (nameOnly) {
            return busstop->getID();
        }
        result = "busStop:" + busstop->getID();
    } else if (chargingStation != nullptr) {
        if (nameOnly) {
            return chargingStation->getID();
        }
        result = "chargingStation:" + chargingStation->getID();
    } else if (overheadWireSegment != nullptr) {
        if (nameOnly) {
            return overheadWireSegment->getID();
        }
        result = "overheadWireSegment:" + overheadWireSegment->getID();
    } else {
        if (nameOnly) {
            return "";
        }
        result = "lane:" + lane->getID() + " pos:" + toString(pars.endPos);
    }
    if (pars.actType != "") {
        result += " actType:" + pars.actType;
    }
    return result;
}


std::pair<std::string, SumoXMLTag>
MSStop::getStoppingPlaceName() const {
    if (busstop != nullptr && !busstop->getMyName().empty()) {
        return std::make_pair(busstop->getMyName(), SUMO_TAG_BUS_STOP);
    } else if (containerstop != nullptr && !containerstop->getMyName().empty()) {
        return std::make_pair(containerstop->getMyName(), SUMO_TAG_CONTAINER_STOP);
    } else if (parkingarea != nullptr && !parkingarea->getMyName().empty()) {
        return std::make_pair(parkingarea->getMyName(), SUMO_TAG_PARKING_AREA);
    } else if (chargingStation != nullptr && !chargingStation->getMyName().empty()) {
        return std::make_pair(chargingStation->getMyName(), SUMO_TAG_CHARGING_STATION);
    } else if (overheadWireSegment != nullptr && !overheadWireSegment->getMyName().empty()) {
        return std::make_pair(overheadWireSegment->getMyName(), SUMO_TAG_OVERHEAD_WIRE_SEGMENT);
    }
    return std::make_pair("", SUMO_TAG_NOTHING);
}


void
MSStop::write(OutputDevice& dev) const {
    SUMOVehicleParameter::Stop tmp = pars;
    tmp.duration = duration;
    if (!triggered && !containerTriggered) {
        // we are writing in the context of saveState. All required
        // transportables have entered and we must prevent the trigger condition
        // to be renewed on loading
        tmp.triggered = false;
        tmp.containerTriggered = false;
    }
    tmp.write(dev, false);
    // if the stop has already started but hasn't ended yet we are writing it in
    // the context of saveState (but we do not want to write the attribute twice
    if (pars.started >= 0 && (pars.parametersSet & STOP_STARTED_SET) == 0) {
        dev.writeAttr(SUMO_ATTR_STARTED, time2string(pars.started));
    }
    XMLHelpers::writeParams(dev, pars);
    dev.closeTag();
}

void
MSStop::initPars(const SUMOVehicleParameter::Stop& stopPar) {
    busstop = MSNet::getInstance()->getStoppingPlace(stopPar.busstop, SUMO_TAG_BUS_STOP);
    containerstop = MSNet::getInstance()->getStoppingPlace(stopPar.containerstop, SUMO_TAG_CONTAINER_STOP);
    parkingarea = static_cast<MSParkingArea*>(MSNet::getInstance()->getStoppingPlace(stopPar.parkingarea, SUMO_TAG_PARKING_AREA));
    chargingStation = MSNet::getInstance()->getStoppingPlace(stopPar.chargingStation, SUMO_TAG_CHARGING_STATION);
    overheadWireSegment = MSNet::getInstance()->getStoppingPlace(stopPar.overheadWireSegment, SUMO_TAG_OVERHEAD_WIRE_SEGMENT);
    duration = stopPar.durationDist.isVariable() ? TIME2STEPS(stopPar.durationDist.sample(MSRouteHandler::getParsingRNG())) : stopPar.duration;
    triggered = stopPar.triggered;
    containerTriggered = stopPar.containerTriggered;
    joinTriggered = stopPar.joinTriggered || stopPar.join != "";
    numExpectedPerson = 0;
    numExpectedUnnamedPerson = 0;
    for (const std::string& id : stopPar.awaitedPersons) {
        // a token of the form *<NUMBER> stands for NUMBER persons with arbitrary ids
        if (id.size() > 1 && id[0] == '*' && id.find_first_not_of("0123456789", 1) == std::string::npos) {
            const int num = StringUtils::toInt(id.substr(1));
            numExpectedUnnamedPerson += num;
            numExpectedPerson += num;
        } else {
            numExpectedPerson++;
        }
    }
    numExpectedContainer = (int)stopPar.awaitedContainers.size();
}


int
MSStop::getStateFlagsOld() const {
    return ((reached ? 1 : 0) + 2 * pars.getFlags());
}


SUMOTime
MSStop::getMinDuration(SUMOTime time) const {
    if (MSGlobals::gUseStopEnded && pars.ended >= 0) {
        return pars.ended - time;
    }
    if (pars.until >= 0) {
        if (duration == -1) {
            return pars.until - time;
        } else {
            return MAX2(duration, pars.until - time);
        }
    } else {
        return duration;
    }
}


SUMOTime
MSStop::getUntil() const {
    return MSGlobals::gUseStopEnded && pars.ended >= 0 ? pars.ended : pars.until;
}


SUMOTime
MSStop::getArrival() const {
    return MSGlobals::gUseStopStarted && pars.started >= 0 ? pars.started : pars.arrival;
}


SUMOTime
MSStop::getArrivalFallback() const {
    SUMOTime result = getArrival();
    if (result < 0) {
        result = getUntil();
        if (result >= 0 && pars.duration >= 0) {
            result -= pars.duration;
        }
    }
    return result;
}


double
MSStop::getSpeed() const {
    return skipOnDemand ? std::numeric_limits<double>::max() : pars.speed;
}


bool
MSStop::isInRange(const double pos, const double tolerance) const {
    return pars.startPos - tolerance <= pos && pars.endPos + tolerance >= pos;
}


std::vector<MSStoppingPlace*>
MSStop::getPlaces() const {
    std::vector<MSStoppingPlace*> result;
    if (busstop != nullptr) {
        result.push_back(busstop);
    }
    if (containerstop != nullptr) {
        result.push_back(containerstop);
    }
    if (parkingarea != nullptr) {
        result.push_back(parkingarea);
    }
    if (chargingStation != nullptr) {
        result.push_back(chargingStation);
    }
    if (overheadWireSegment != nullptr) {
        result.push_back(overheadWireSegment);
    }
    return result;
}


void
MSStop::replaceStoppingPlace(MSStoppingPlace* sp) {
    // @note: assume iterator edge is handled elsewhere
    assert(*edge == &sp->getLane().getEdge());
    lane = &sp->getLane();
    SUMOVehicleParameter::Stop& ncPars = const_cast<SUMOVehicleParameter::Stop&>(pars);
    ncPars.edge = lane->getEdge().getID();
    ncPars.lane = lane->getID();
    ncPars.startPos = sp->getBeginLanePosition();
    ncPars.endPos = sp->getEndLanePosition();
    if (MSGlobals::gUseMesoSim) {
        segment = MSGlobals::gMesoNet->getSegmentForEdge(lane->getEdge(), sp->getEndLanePosition());
    }
    switch (sp->getElement()) {
        case SUMO_TAG_BUS_STOP:
        case SUMO_TAG_TRAIN_STOP:
            busstop = sp;
            ncPars.busstop = sp->getID();
            break;
        case SUMO_TAG_CONTAINER_STOP:
            containerstop = sp;
            ncPars.containerstop = sp->getID();
            break;
        case SUMO_TAG_PARKING_AREA:
            parkingarea = dynamic_cast<MSParkingArea*>(sp);
            ncPars.parkingarea = sp->getID();
            break;
        case SUMO_TAG_CHARGING_STATION:
            chargingStation = sp;
            ncPars.chargingStation = sp->getID();
            break;
        case SUMO_TAG_OVERHEAD_WIRE_SEGMENT:
            overheadWireSegment = sp;
            ncPars.overheadWireSegment = sp->getID();
            break;
        default:
            // should not happen
            assert(false);
    }
}

/****************************************************************************/
