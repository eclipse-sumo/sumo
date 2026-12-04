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

#include <algorithm>
#include <utils/common/ToString.h>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/options/OptionsCont.h>
#include <utils/common/MsgHandler.h>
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
NBParking::write(OutputDevice& device, NBEdgeCont& ec) const {
    const NBEdge* e = ec.retrieve(myEdgeID);
    if (e != nullptr) {
        if ((e->getPermissions() & SVC_PASSENGER) == 0) {
            WRITE_WARNINGF(TL("Ignoring parking area on edge '%' due to invalid permissions."), e->getID());
            return;
        }
        // Clearances apply at the original junction corners.
        int capacity = (int)((e->getFinalLength() - myStartClearance - myEndClearance) / 7.5);
        if (capacity <= 0) {
            WRITE_WARNINGF(TL("Ignoring parking area on edge '%' due to insufficient space."), e->getID());
            return;
        }
        int lane = 0;
        for (; lane < e->getNumLanes(); ++lane) {
            if ((e->getPermissions(lane) & SVC_PASSENGER) != 0) {
                break;
            }
        }
        device.openTag(SUMO_TAG_PARKING_AREA);
        device.writeAttr(SUMO_ATTR_ID, getID());
        device.writeAttr(SUMO_ATTR_LANE, e->getLaneID(lane));
        device.writeAttr(SUMO_ATTR_STARTPOS, myStartClearance);
        if (myEndClearance != 0) {
            device.writeAttr(SUMO_ATTR_ENDPOS, -myEndClearance);
        }
        device.writeAttr(SUMO_ATTR_ROADSIDE_CAPACITY, capacity);
        if (!myName.empty()) {
            device.writeAttr(SUMO_ATTR_NAME, myName);
        }
        device.closeTag();
    } else {
        WRITE_WARNINGF(TL("Could not find edge for parkingArea '%'."), getID());
    }
    // XXX else: prevent edge merging via --geometry.remove
}


NBParking
NBParking::forEdgePart(const std::string& id, const NBEdge& edge, bool first, bool last) const {
    NBParking result(id, edge.getID(), myName);
    result.myStartClearance = first ? myStartClearance : 0;
    result.myEndClearance = last ? myEndClearance : 0;
    return result;
}


void
NBParkingCont::addEdges2Keep(const OptionsCont& oc, std::set<std::string>& into) {
    if (oc.exists("parking-output") && oc.isSet("parking-output")) {
        for (NBParking& p : *this) {
            into.insert(p.getEdgeID());
        }
    }
}


void
NBParkingCont::splitEdge(const std::string& edgeID, const std::vector<NBEdge*>& parts) {
    const auto affected = std::find_if(begin(), end(), [&edgeID](const NBParking& parking) {
        return parking.getEdgeID() == edgeID;
    });
    if (affected == end()) {
        return;
    }
    std::set<std::string> ids;
    for (const NBParking& parking : *this) {
        ids.insert(parking.getID());
    }
    std::vector<NBParking> additions;
    for (auto it = affected; it != end(); ++it) {
        if (it->getEdgeID() == edgeID) {
            const NBParking original = *it;
            *it = original.forEdgePart(original.getID(), *parts.front(), true, false);
            size_t suffix = 1;
            for (size_t i = 1; i < parts.size(); ++i) {
                std::string id;
                do {
                    id = original.getID() + "#" + toString(suffix++);
                } while (!ids.insert(id).second);
                additions.push_back(original.forEdgePart(id, *parts[i], false, i + 1 == parts.size()));
            }
        }
    }
    insert(end(), additions.begin(), additions.end());
}
