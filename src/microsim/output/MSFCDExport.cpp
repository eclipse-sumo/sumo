/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2012-2026 German Aerospace Center (DLR) and others.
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
/// @file    MSFCDExport.cpp
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @author  Mario Krumnow
/// @author  Michael Behrisch
/// @date    2012-04-26
///
// Realises dumping Floating Car Data (FCD) Data
/****************************************************************************/
#include <config.h>

#include <utils/common/iodevices/OutputDevice.h>
#include <utils/options/OptionsCont.h>
#include <utils/sysframe/GeoConvHelper.h>
#include <utils/geom/GeomHelper.h>
#include <utils/shapes/SUMOPolygon.h>
#include <libsumo/Helper.h>
#include <microsim/devices/MSDevice_FCD.h>
#include <microsim/devices/MSTransportableDevice_FCD.h>
#include <microsim/MSEdgeControl.h>
#include <microsim/MSEdge.h>
#include <microsim/MSLane.h>
#include <microsim/MSLeaderInfo.h>
#include <microsim/MSGlobals.h>
#include <microsim/MSNet.h>
#include <microsim/MSVehicle.h>
#include <microsim/lcmodels/MSAbstractLaneChangeModel.h>
#include <microsim/transportables/MSPerson.h>
#include <microsim/transportables/MSTransportableControl.h>
#include <microsim/MSVehicleControl.h>
#include <mesosim/MEVehicle.h>
#include "MSEmissionExport.h"
#include "MSFCDExport.h"


// ===========================================================================
// method definitions
// ===========================================================================
void
MSFCDExport::write(OutputDevice& of, const SUMOTime timestep, const SumoXMLTag tag) {
    MSDevice_FCD::initOnce();
    const SUMOTime period = MSDevice_FCD::getPeriod();
    const SUMOTime begin = MSDevice_FCD::getBegin();
    if ((period > 0 && (timestep - begin) % period != 0) || timestep < begin) {
        return;
    }
    const SumoXMLAttrMask& mask = MSDevice_FCD::getWrittenAttributes();
    const bool useGeo = MSDevice_FCD::useGeo();
    const bool useUTM = MSDevice_FCD::useUTM();
    const double maxLeaderDistance = MSDevice_FCD::getMaxLeaderDistance();
    const std::vector<std::string>& params = MSDevice_FCD::getParamsToWrite();
    MSNet* net = MSNet::getInstance();
    MSVehicleControl& vc = net->getVehicleControl();
    const double radius = MSDevice_FCD::getRadius();
    const bool filter = MSDevice_FCD::getEdgeFilter().size() > 0;
    const bool shapeFilter = MSDevice_FCD::hasShapeFilter();
    std::set<const Named*> inRadius;
    if (radius > 0) {
        // collect all vehicles in radius around equipped vehicles
        for (MSVehicleControl::constVehIt it = vc.loadedVehBegin(); it != vc.loadedVehEnd(); ++it) {
            const SUMOVehicle* veh = it->second;
            if (isVisible(veh) && hasOwnOutput(veh, filter, shapeFilter)) {
                PositionVector shape;
                shape.push_back(veh->getPosition());
                libsumo::Helper::collectObjectsInRange(libsumo::CMD_GET_VEHICLE_VARIABLE, shape, radius, inRadius);
                libsumo::Helper::collectObjectsInRange(libsumo::CMD_GET_PERSON_VARIABLE, shape, radius, inRadius);
            }
        }
    }

    bool wroteTimestep = false;
    auto openTimestep = [&]() {
        if (!wroteTimestep) {
            of.openTag("timestep").writeTime(SUMO_ATTR_TIME, timestep);
            wroteTimestep = true;
        }
    };
    if (!MSDevice_FCD::skipEmpty()) {
        openTimestep();
    }
    for (MSVehicleControl::constVehIt it = vc.loadedVehBegin(); it != vc.loadedVehEnd(); ++it) {
        const SUMOVehicle* const veh = it->second;
        if (isVisible(veh)) {
            const bool hasOutput = (tag == SUMO_TAG_NOTHING || tag == SUMO_TAG_VEHICLE) && hasOwnOutput(veh, filter, shapeFilter, (radius > 0 && inRadius.count(veh) > 0));
            if (hasOutput) {
                openTimestep();
                const MSVehicle* const microVeh = MSGlobals::gUseMesoSim ? nullptr : static_cast<const MSVehicle*>(veh);
                Position pos = veh->getPosition();
                if (useGeo) {
                    of.setPrecision(gPrecisionGeo);
                    GeoConvHelper::getFinal().cartesian2geo(pos);
                } else if (useUTM) {
                    pos.sub(GeoConvHelper::getFinal().getOffset());
                }
                of.openTag(SUMO_TAG_VEHICLE);
                of.writeAttr(SUMO_ATTR_ID, veh->getID());
                of.writeOptionalAttr(SUMO_ATTR_X, pos.x(), mask);
                of.writeOptionalAttr(SUMO_ATTR_Y, pos.y(), mask);
                of.setPrecision(gPrecision);
                of.writeOptionalAttr(SUMO_ATTR_Z, pos.z(), mask);
                of.writeFuncAttr(SUMO_ATTR_ANGLE, [ = ]() {
                    return GeomHelper::naviDegree(veh->getAngle());
                }, mask);
                of.writeFuncAttr(SUMO_ATTR_TYPE, [ = ]() {
                    return veh->getVehicleType().getID();
                }, mask);
                of.writeFuncAttr(SUMO_ATTR_SPEED, [ = ]() {
                    return veh->getSpeed();
                }, mask);
                of.writeFuncAttr(SUMO_ATTR_SPEEDREL, [ = ]() {
                    const double speedLimit = veh->getEdge()->getSpeedLimit();
                    return speedLimit > 0 ? veh->getSpeed() / speedLimit : 0.;
                }, mask);
                of.writeFuncAttr(SUMO_ATTR_POSITION, [ = ]() {
                    return veh->getPositionOnLane();
                }, mask);
                of.writeFuncAttr(SUMO_ATTR_LANE, [ = ]() {
                    return MSGlobals::gUseMesoSim ? "" : microVeh->getLane()->getID();
                }, mask, MSGlobals::gUseMesoSim);
                of.writeFuncAttr(SUMO_ATTR_EDGE, [ = ]() {
                    return veh->getCurrentEdge()->getID();
                }, mask, !MSGlobals::gUseMesoSim);
                of.writeFuncAttr(SUMO_ATTR_SLOPE, [ = ]() {
                    return veh->getSlope();
                }, mask);
                if (!MSGlobals::gUseMesoSim) {
                    of.writeFuncAttr(SUMO_ATTR_SIGNALS, [ = ]() {
                        return microVeh->getSignals();
                    }, mask);
                    of.writeFuncAttr(SUMO_ATTR_ACCELERATION, [ = ]() {
                        return microVeh->getAcceleration();
                    }, mask);
                    of.writeFuncAttr(SUMO_ATTR_ACCELERATION_LAT, [ = ]() {
                        return microVeh->getLaneChangeModel().getAccelerationLat();
                    }, mask);
                    of.writeFuncAttr(SUMO_ATTR_SPEED_VEC, [ = ]() {
                        return GeomHelper::vectorize(microVeh->getSpeed(), microVeh->getAngle());
                    }, mask);
                    of.writeFuncAttr(SUMO_ATTR_ACCEL_VEC, [ = ]() {
                        return GeomHelper::vectorize(microVeh->getAcceleration(), microVeh->getAngle());
                    }, mask);
                }
                of.writeFuncAttr(SUMO_ATTR_DISTANCE, [ = ]() {
                    double lanePos = veh->getPositionOnLane();
                    if (!MSGlobals::gUseMesoSim && microVeh->getLane()->isInternal()) {
                        lanePos = microVeh->getRoute().getDistanceBetween(0., lanePos, microVeh->getEdge()->getLanes()[0], microVeh->getLane(),
                                  microVeh->getRoutePosition());
                    }
                    return veh->getEdge()->getDistanceAt(lanePos);
                }, mask);
                of.writeFuncAttr(SUMO_ATTR_ODOMETER, [ = ]() {
                    return veh->getOdometer();
                }, mask);
                of.writeFuncAttr(SUMO_ATTR_POSITION_LAT, [ = ]() {
                    return veh->getLateralPositionOnLane();
                }, mask);
                if (!MSGlobals::gUseMesoSim) {
                    of.writeFuncAttr(SUMO_ATTR_SPEED_LAT, [ = ]() {
                        return microVeh->getLaneChangeModel().getSpeedLat();
                    }, mask);
                }
                if (maxLeaderDistance >= 0 && !MSGlobals::gUseMesoSim) {
                    if (MSGlobals::gSublane) {
                        double dist = maxLeaderDistance;
                        if (dist == 0) {
                            dist = microVeh->getCarFollowModel().brakeGap(microVeh->getSpeed()) + microVeh->getVehicleType().getMinGap();
                        }
                        std::vector<const MSVehicle*> leaderVehs;
                        std::map<const MSVehicle*, double> minGaps;
                        auto collectOnLane = [&](const MSLane* lane, const double latOffset) {
                            if (lane == nullptr) {
                                return;
                            }
                            int rightmost, leftmost;
                            MSLeaderDistanceInfo probe(lane->getWidth(), nullptr, 0.);
                            probe.getSubLanes(microVeh, latOffset, rightmost, leftmost);
                            if (rightmost > leftmost) {
                                return;
                            }
                            const double vehPos = microVeh->getPositionOnLane(lane);
                            MSLeaderDistanceInfo leaders(lane->getWidth(), microVeh, latOffset);
                            const MSLeaderInfo ahead = lane->getLastVehicleInformation(microVeh, latOffset, vehPos, false);
                            for (int i = rightmost; i <= leftmost; ++i) {
                                const MSVehicle* lead = ahead[i];
                                if (lead != nullptr && lead != microVeh) {
                                    const double gap = lead->getBackPositionOnLane(lane) - vehPos - microVeh->getVehicleType().getMinGap();
                                    leaders.addLeader(lead, gap, 0, i);
                                }
                            }
                            if (leaders.numFreeSublanes() > 0 || lane->isInternal()) {
                                const double seen = lane->getLength() - vehPos;
                                std::vector<MSLane*> laneConts = microVeh->getBestLanesContinuation(lane);
                                if (!laneConts.empty()) {
                                    double contDist = seen;
                                    for (int j = 1; j < (int)laneConts.size(); ++j) {
                                        if (laneConts[j] != nullptr) {
                                            contDist += laneConts[j]->getLength();
                                        }
                                    }
                                    int routeOffset = (int)laneConts.size();
                                    while (contDist < dist && microVeh->getRoutePosition() + routeOffset < microVeh->getRoute().size()) {
                                        const MSEdge* nextEdge = *(microVeh->getCurrentRouteEdge() + routeOffset);
                                        if (nextEdge->getNumLanes() == 1) {
                                            MSLane* nextSingleLane = nextEdge->getLanes().front();
                                            laneConts.push_back(nextSingleLane);
                                            contDist += nextSingleLane->getLength();
                                            routeOffset++;
                                        } else {
                                            break;
                                        }
                                    }
                                }
                                lane->getLeadersOnConsecutive(dist, seen, 0., microVeh, laneConts, leaders);
                            }
                            for (int i = rightmost; i <= leftmost; ++i) {
                                const CLeaderDist ld = leaders[i];
                                if (ld.first != nullptr && ld.first != microVeh && ld.second <= dist) {
                                    const double netGap = ld.second + microVeh->getVehicleType().getMinGap();
                                    auto it = minGaps.find(ld.first);
                                    if (it == minGaps.end()) {
                                        leaderVehs.push_back(ld.first);
                                        minGaps[ld.first] = netGap;
                                    } else {
                                        it->second = MIN2(it->second, netGap);
                                    }
                                }
                            }
                        };
                        collectOnLane(microVeh->getLane(), 0.);
                        const MSLane* shadowLane = microVeh->getLaneChangeModel().getShadowLane();
                        if (shadowLane != nullptr) {
                            collectOnLane(shadowLane, microVeh->getLatOffset(shadowLane));
                        }
                        const int prec = of.getPrecision();
                        of.writeFuncAttr(SUMO_ATTR_LEADER_ID, [&]() {
                            return toString(leaderVehs);
                        }, mask);
                        of.writeFuncAttr(SUMO_ATTR_LEADER_SPEED, [&]() -> std::string {
                            if (leaderVehs.empty()) {
                                return "-1";
                            }
                            std::vector<double> speeds;
                            speeds.reserve(leaderVehs.size());
                            for (const MSVehicle* lv : leaderVehs) {
                                speeds.push_back(lv->getSpeed());
                            }
                            return joinToString(speeds, " ", prec);
                        }, mask);
                        of.writeFuncAttr(SUMO_ATTR_LEADER_GAP, [&]() -> std::string {
                            if (leaderVehs.empty()) {
                                return "-1";
                            }
                            std::vector<double> gaps;
                            gaps.reserve(leaderVehs.size());
                            for (const MSVehicle* lv : leaderVehs) {
                                gaps.push_back(minGaps[lv]);
                            }
                            return joinToString(gaps, " ", prec);
                        }, mask);
                    } else {
                        const std::pair<const MSVehicle* const, double> leader = microVeh->getLeader(maxLeaderDistance);
                        if (leader.first != nullptr) {
                            of.writeFuncAttr(SUMO_ATTR_LEADER_ID, [ = ]() {
                                return leader.first->getID();
                            }, mask);
                            of.writeFuncAttr(SUMO_ATTR_LEADER_SPEED, [ = ]() {
                                return leader.first->getSpeed();
                            }, mask);
                            of.writeFuncAttr(SUMO_ATTR_LEADER_GAP, [ = ]() {
                                return leader.second + microVeh->getVehicleType().getMinGap();
                            }, mask);
                        } else {
                            of.writeFuncAttr(SUMO_ATTR_LEADER_ID, [ = ]() {
                                return "";
                            }, mask);
                            of.writeFuncAttr(SUMO_ATTR_LEADER_SPEED, [ = ]() {
                                return -1;
                            }, mask);
                            of.writeFuncAttr(SUMO_ATTR_LEADER_GAP, [ = ]() {
                                return -1;
                            }, mask);
                        }
                    }
                }
                for (const std::string& key : params) {
                    std::string error;
                    const std::string value = static_cast<const MSBaseVehicle*>(veh)->getPrefixedParameter(key, error);
                    if (value != "") {
                        of.writeAttr(StringUtils::escapeXML(key), StringUtils::escapeXML(value));
                    }
                }
                of.writeFuncAttr(SUMO_ATTR_ARRIVALDELAY, [ = ]() {
                    const double arrivalDelay = static_cast<const MSBaseVehicle*>(veh)->getStopArrivalDelay();
                    if (arrivalDelay == INVALID_DOUBLE) {
                        // no upcoming stop also means that there is no delay
                        return 0.;
                    }
                    return arrivalDelay;
                }, mask);
                of.writeFuncAttr(SUMO_ATTR_DELAY, [ = ]() {
                    const double delay = static_cast<const MSBaseVehicle*>(veh)->getStopDelay();
                    if (delay < 0) {
                        // no upcoming stop also means that there is no delay
                        return 0.;
                    }
                    return delay;
                }, mask);
                if (MSGlobals::gUseMesoSim) {
                    const MEVehicle* mesoVeh = static_cast<const MEVehicle*>(veh);
                    of.writeFuncAttr(SUMO_ATTR_SEGMENT, [ = ]() {
                        return mesoVeh->getSegmentIndex();
                    }, mask);
                    of.writeFuncAttr(SUMO_ATTR_QUEUE, [ = ]() {
                        return mesoVeh->getQueIndex();
                    }, mask);
                    of.writeFuncAttr(SUMO_ATTR_ENTRYTIME, [ = ]() {
                        return mesoVeh->getLastEntryTimeSeconds();
                    }, mask);
                    of.writeFuncAttr(SUMO_ATTR_EVENTTIME, [ = ]() {
                        return mesoVeh->getEventTimeSeconds();
                    }, mask);
                    of.writeFuncAttr(SUMO_ATTR_BLOCKTIME, [ = ]() {
                        return mesoVeh->getBlockTime() == SUMOTime_MAX ? -1.0 : mesoVeh->getBlockTimeSeconds();
                    }, mask);
                }
                of.writeFuncAttr(SUMO_ATTR_TAG, [ = ]() {
                    return toString(SUMO_TAG_VEHICLE);
                }, mask);
                of.writeOptionalAttr(SUMO_ATTR_PERSON_NUMBER, veh->getPersonNumber(), mask);
                of.writeOptionalAttr(SUMO_ATTR_CONTAINER_NUMBER, veh->getContainerNumber(), mask);
                MSEmissionExport::writeEmissions(of, static_cast<const MSBaseVehicle*>(veh), false, mask);
                of.closeTag();
            }
            // write persons and containers in the vehicle
            if (tag == SUMO_TAG_NOTHING || tag == SUMO_TAG_PERSON) {
                const MSEdge* edge = MSGlobals::gUseMesoSim ? veh->getEdge() : &veh->getLane()->getEdge();
                for (const MSTransportable* const person : veh->getPersons()) {
                    if (hasOwnOutput(person, filter, shapeFilter, inRadius.count(person) > 0)) {
                        openTimestep();
                        writeTransportable(of, edge, person, veh, SUMO_TAG_PERSON, useGeo, mask);
                    }
                }
                for (const MSTransportable* const container : veh->getContainers()) {
                    if (hasOwnOutput(container, filter, shapeFilter, inRadius.count(container) > 0)) {
                        openTimestep();
                        writeTransportable(of, edge, container, veh, SUMO_TAG_CONTAINER, useGeo, mask);
                    }
                }
            }
        }
    }
    if (tag == SUMO_TAG_NOTHING || tag == SUMO_TAG_PERSON) {
        if (net->hasPersons() && net->getPersonControl().hasTransportables()) {
            // write persons who are not in a vehicle
            for (const MSEdge* const e : net->getEdgeControl().getEdges()) {
                if (filter && MSDevice_FCD::getEdgeFilter().count(e) == 0) {
                    continue;
                }
                for (const MSTransportable* const person : e->getSortedPersons(timestep)) {
                    if (hasOwnOutput(person, filter, shapeFilter, inRadius.count(person) > 0)) {
                        openTimestep();
                        writeTransportable(of, e, person, nullptr, SUMO_TAG_PERSON, useGeo, mask);
                    }
                }
            }
        }
        if (net->hasContainers() && net->getContainerControl().hasTransportables()) {
            // write containers which are not in a vehicle
            for (const MSEdge* const e : net->getEdgeControl().getEdges()) {
                if (filter && MSDevice_FCD::getEdgeFilter().count(e) == 0) {
                    continue;
                }
                for (MSTransportable* container : e->getSortedContainers(timestep)) {
                    if (hasOwnOutput(container, filter, shapeFilter, inRadius.count(container) > 0)) {
                        openTimestep();
                        writeTransportable(of, e, container, nullptr, SUMO_TAG_CONTAINER, useGeo, mask);
                    }
                }
            }
        }
    }
    if (wroteTimestep) {
        of.closeTag();
    }
}


bool
MSFCDExport::isVisible(const SUMOVehicle* veh) {
    return veh->isOnRoad() || veh->isParking() || veh->isRemoteControlled();
}


bool
MSFCDExport::hasOwnOutput(const SUMOVehicle* veh, bool filter, bool shapeFilter, bool isInRadius) {
    return ((!filter || MSDevice_FCD::getEdgeFilter().count(veh->getEdge()) > 0)
            && (!shapeFilter || MSDevice_FCD::shapeFilter(veh))
            && ((veh->getDevice(typeid(MSDevice_FCD)) != nullptr) || isInRadius));
}


bool
MSFCDExport::hasOwnOutput(const MSTransportable* p, bool filter, bool shapeFilter, bool isInRadius) {
    return ((!filter || MSDevice_FCD::getEdgeFilter().count(p->getEdge()) > 0)
            && (!shapeFilter || MSDevice_FCD::shapeFilter(p))
            && ((p->getDevice(typeid(MSTransportableDevice_FCD)) != nullptr) || isInRadius));
}


void
MSFCDExport::writeTransportable(OutputDevice& of, const MSEdge* const e, const MSTransportable* const p, const SUMOVehicle* const v,
                                const SumoXMLTag tag, const bool useGeo, const SumoXMLAttrMask mask) {
    Position pos = p->getPosition();
    if (useGeo) {
        of.setPrecision(gPrecisionGeo);
        GeoConvHelper::getFinal().cartesian2geo(pos);
    }
    of.openTag(tag);
    of.writeAttr(SUMO_ATTR_ID, p->getID());
    of.writeOptionalAttr(SUMO_ATTR_X, pos.x(), mask);
    of.writeOptionalAttr(SUMO_ATTR_Y, pos.y(), mask);
    of.setPrecision(gPrecision);
    of.writeOptionalAttr(SUMO_ATTR_Z, pos.z(), mask);
    of.writeOptionalAttr(SUMO_ATTR_ANGLE, GeomHelper::naviDegree(p->getAngle()), mask);
    of.writeOptionalAttr(SUMO_ATTR_TYPE, p->getVehicleType().getID(), mask);
    of.writeOptionalAttr(SUMO_ATTR_SPEED, p->getSpeed(), mask);
    of.writeOptionalAttr(SUMO_ATTR_SPEEDREL, e->getSpeedLimit() > 0 ? p->getSpeed() / e->getSpeedLimit() : 0., mask);
    of.writeOptionalAttr(SUMO_ATTR_POSITION, p->getEdgePos(), mask);
    of.writeOptionalAttr(SUMO_ATTR_LANE, "", mask, true);
    of.writeOptionalAttr(SUMO_ATTR_EDGE, e->getID(), mask);
    const auto slope = e->getGradeSlope();
    of.writeOptionalAttr(SUMO_ATTR_SLOPE, slope ? *slope : e->getLanes()[0]->getShape().slopeDegreeAtOffset(p->getEdgePos()), mask);
    of.writeOptionalAttr(SUMO_ATTR_VEHICLE, v == nullptr ? "" : v->getID(), mask);
    of.writeOptionalAttr(SUMO_ATTR_STAGE, p->getCurrentStageDescription(), mask);
    of.writeOptionalAttr(SUMO_ATTR_TAG, toString(tag), mask);
    of.closeTag();
}


/****************************************************************************/
