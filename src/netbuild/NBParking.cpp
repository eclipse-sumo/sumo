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
/// @file    NBParking.cpp
/// @author  Jakob Erdmann
/// @date    Tue, 14 Nov 2017
///
// The representation of an imported parking area
/****************************************************************************/
#include <config.h>

#include <cmath>
#include <map>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/options/OptionsCont.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/StdDefs.h>
#include <utils/geom/GeomHelper.h>
#include "NBParking.h"
#include "NBEdge.h"
#include "NBEdgeCont.h"


// ===========================================================================
// method definitions
// ===========================================================================
NBParking::NBParking(const std::string& id, const std::string& edgeID, const std::string& name) :
    Named(id),
    myEdgeID(edgeID),
    myName(name) {
}

void
NBParking::setStreetParkingDetails(const std::string& capacityGroup, int capacity, double angle, bool flipSide) {
    myCapacityGroup = capacityGroup;
    myMappedCapacity = capacity;
    myAngle = angle;
    myFlipSide = flipSide;
}


double
NBParking::usableLength(const NBEdge& edge) const {
    const double available = edge.getFinalLength() - 2 * CORNER_CLEARANCE;
    return available > POSITION_EPS ? available : 0.;
}


void
NBParking::write(OutputDevice& device, const NBEdgeCont& ec, int allocatedCapacity) const {
    if (allocatedCapacity == 0) {
        return;
    }
    const NBEdge* e = ec.retrieve(myEdgeID);
    if (e != nullptr) {
        if ((e->getPermissions() & SVC_PASSENGER) == 0) {
            WRITE_WARNINGF(TL("Ignoring parking area on edge '%' due to invalid permissions."), e->getID());
            return;
        }
        const double curbFactor = std::abs(std::sin(DEG2RAD(myAngle)));
        const double spaceLength = curbFactor > NUMERICAL_EPS ? SUMO_const_laneWidth / curbFactor : 7.5;
        const int capacity = allocatedCapacity >= 0 ? allocatedCapacity : (int)(usableLength(*e) / spaceLength);
        if (capacity <= 0) {
            WRITE_WARNINGF(TL("Ignoring parking area on edge '%' due to insufficient space."), e->getID());
            return;
        }
        int lane = 0;
        const int lastLane = e->getNumLanes() - 1;
        for (; lane < e->getNumLanes(); ++lane) {
            const int curbLane = myFlipSide ? lastLane - lane : lane;
            if ((e->getPermissions(curbLane) & SVC_PASSENGER) != 0) {
                lane = curbLane;
                break;
            }
        }
        device.openTag(SUMO_TAG_PARKING_AREA);
        device.writeAttr(SUMO_ATTR_ID, getID());
        device.writeAttr(SUMO_ATTR_LANE, e->getLaneID(lane));
        device.writeAttr(SUMO_ATTR_STARTPOS, CORNER_CLEARANCE);
        device.writeAttr(SUMO_ATTR_ENDPOS, -CORNER_CLEARANCE);
        device.writeAttr(SUMO_ATTR_ROADSIDE_CAPACITY, capacity);
        if (myAngle != 0) {
            device.writeAttr(SUMO_ATTR_ANGLE, myAngle);
            device.writeAttr(SUMO_ATTR_LENGTH, 5);
        }
        if (myFlipSide) {
            device.writeAttr(SUMO_ATTR_LEFTHAND, myFlipSide);
        }
        if (!myName.empty()) {
            device.writeAttr(SUMO_ATTR_NAME, myName);
        }
        device.closeTag();
    } else {
        WRITE_WARNINGF(TL("Could not find edge for parkingArea '%'."), getID());
    }
    // XXX else: prevent edge merging via --geometry.remove
}


void
NBParkingCont::write(OutputDevice& device, const NBEdgeCont& ec) const {
    struct CapacityAllocation {
        double totalLength = 0;
        double assignedLength = 0;
        int assignedCapacity = 0;
    };
    std::map<std::string, CapacityAllocation> groups;
    const auto availableLength = [&ec](const NBParking& parking) {
        const NBEdge* edge = ec.retrieve(parking.getEdgeID());
        return edge != nullptr && (edge->getPermissions() & SVC_PASSENGER) != 0 ? parking.usableLength(*edge) : 0.;
    };
    for (const NBParking& parking : *this) {
        if (parking.myMappedCapacity >= 0) {
            groups[parking.myCapacityGroup].totalLength += availableLength(parking);
        }
    }
    for (const NBParking& parking : *this) {
        int capacity = -1;
        if (parking.myMappedCapacity >= 0) {
            CapacityAllocation& group = groups.at(parking.myCapacityGroup);
            capacity = 0;
            if (group.totalLength > 0) {
                group.assignedLength += availableLength(parking);
                const int cumulativeCapacity = (int)std::lround(parking.myMappedCapacity * group.assignedLength / group.totalLength);
                capacity = cumulativeCapacity - group.assignedCapacity;
                group.assignedCapacity = cumulativeCapacity;
            }
        }
        parking.write(device, ec, capacity);
    }
}


void
NBParkingCont::addEdges2Keep(const OptionsCont& oc, std::set<std::string>& into) {
    if (oc.exists("parking-output") && oc.isSet("parking-output")) {
        for (NBParking& p : *this) {
            into.insert(p.getEdgeID());
        }
    }
}
