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
/// @file    NBParking.h
/// @author  Jakob Erdmann
/// @date    Tue, 14 Nov 2017
///
// The representation of an imported parking area
/****************************************************************************/
#pragma once
#include <config.h>

#include <string>
#include "utils/common/Named.h"


// ===========================================================================
// class declarations
// ===========================================================================
class OutputDevice;
class NBEdgeCont;
class OptionsCont;


// ===========================================================================
// class definitions
// ===========================================================================
/**
* @class NBParking
* @brief The representation of an imported parking area
*/
class NBParking : public Named {

public:
    /**@brief Constructor
    * @param[in] id The id of the parking area
    * @param[in] edgeID The edge id of the parking area
    * @param[in] name The optional verbose description of the parking area
    * @param[in] passengerLaneFromLeft Rank of target passenger lane from the left (-1 for rightmost passenger lane)
    * @param[in] onRoad Whether vehicles park on the lane itself
    * @param[in] lefthand Whether the parking area is located on the opposite side of the lane
    * @param[in] width The optional width of the parking spaces (0 for SUMO default)
    * @param[in] cornerDistance Margin to leave free at both ends of the edge in meters
    */
    NBParking(const std::string& id, const std::string& edgeID, const std::string& name = "",
              int passengerLaneFromLeft = -1, bool onRoad = false, bool lefthand = false,
              double width = 0, int cornerDistance = 5);

    void write(OutputDevice& device, NBEdgeCont& ec) const;

    const std::string getEdgeID() const {
        return myEdgeID;
    }

private:
    std::string myEdgeID;
    std::string myName;
    int myPassengerLaneFromLeft;
    bool myOnRoad;
    bool myLefthand;
    double myWidth;
    int myCornerDistance;

};

class NBParkingCont : public std::vector<NBParking> {

public:
    /// @brief add edges that must be kept
    void addEdges2Keep(const OptionsCont& oc, std::set<std::string>& into);
};
