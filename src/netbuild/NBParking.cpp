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

#include <utils/common/iodevices/OutputDevice.h>
#include <utils/options/OptionsCont.h>
#include <utils/common/MsgHandler.h>
#include "NBParking.h"
#include "NBEdge.h"
#include "NBEdgeCont.h"


// ===========================================================================
// method definitions
// ===========================================================================
NBParking::NBParking(const std::string& id, const std::string& edgeID, const std::string& name,
                     int passengerLaneFromLeft, bool onRoad, bool lefthand,
                     double width, int cornerDistance) :
    Named(id),
    myEdgeID(edgeID),
    myName(name),
    myPassengerLaneFromLeft(passengerLaneFromLeft),
    myOnRoad(onRoad),
    myLefthand(lefthand),
    myWidth(width),
    myCornerDistance(cornerDistance) {
}

void
NBParking::write(OutputDevice& device, NBEdgeCont& ec) const {
    const NBEdge* e = ec.retrieve(myEdgeID);
    if (e != nullptr) {
        if ((e->getPermissions() & SVC_PASSENGER) == 0) {
            WRITE_WARNINGF(TL("Ignoring parking area on edge '%' due to invalid permissions."), e->getID());
            return;
        }
        int capacity = (int)((e->getFinalLength() - 2 * myCornerDistance) / 7.5);
        if (capacity <= 0) {
            WRITE_WARNINGF(TL("Ignoring parking area on edge '%' due to insufficient space."), e->getID());
            return;
        }
        int lane = -1;
        if (myPassengerLaneFromLeft >= 0) {
            int rank = 0;
            for (int i = e->getNumLanes() - 1; i >= 0; --i) {
                if ((e->getPermissions(i) & SVC_PASSENGER) != 0) {
                    if (rank == myPassengerLaneFromLeft) {
                        lane = i;
                        break;
                    }
                    ++rank;
                }
            }
        } else {
            for (int i = 0; i < e->getNumLanes(); ++i) {
                if ((e->getPermissions(i) & SVC_PASSENGER) != 0) {
                    lane = i;
                    break;
                }
            }
        }
        if (lane < 0) {
            WRITE_WARNINGF(TL("Ignoring parking area on edge '%' due to invalid permissions."), e->getID());
            return;
        }
        device.openTag(SUMO_TAG_PARKING_AREA);
        device.writeAttr(SUMO_ATTR_ID, getID());
        device.writeAttr(SUMO_ATTR_LANE, e->getLaneID(lane));
        if (myCornerDistance > 0) {
            device.writeAttr(SUMO_ATTR_STARTPOS, myCornerDistance);
            device.writeAttr(SUMO_ATTR_ENDPOS, -myCornerDistance);
        }
        device.writeAttr(SUMO_ATTR_ROADSIDE_CAPACITY, capacity);
        if (myWidth > 0) {
            device.writeAttr(SUMO_ATTR_WIDTH, myWidth);
        }
        if (myOnRoad) {
            device.writeAttr(SUMO_ATTR_ONROAD, "true");
        }
        if (myLefthand) {
            device.writeAttr(SUMO_ATTR_LEFTHAND, "true");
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
NBParkingCont::addEdges2Keep(const OptionsCont& oc, std::set<std::string>& into) {
    if (oc.exists("parking-output") && oc.isSet("parking-output")) {
        for (NBParking& p : *this) {
            into.insert(p.getEdgeID());
        }
    }
}
