/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2010-2026 German Aerospace Center (DLR) and others.
// activitygen module
// Copyright 2010 TUM (Technische Universitaet Muenchen, http://www.tum.de/)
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
/// @file    AGCity.h
/// @author  Piotr Woznica
/// @author  Daniel Krajzewicz
/// @author  Walter Bamberger
/// @author  Michael Behrisch
/// @date    July 2010
///
// City class that contains all other objects of the city: in particular
// streets, households, bus lines, work positions and schools
/****************************************************************************/
#pragma once
#include <config.h>

#include <iostream>
#include <vector>
#include <list>
#include <map>
#include <utility>
#include <utils/common/SUMOVehicleClass.h>
#include "AGPosition.h"
#include "AGDataAndStatistics.h"
#include "AGSchool.h"
#include "AGBusLine.h"
#include "AGWorkPosition.h"
#include "AGHousehold.h"


// ===========================================================================
// class declarations
// ===========================================================================
class AGHousehold;
class RONet;


// ===========================================================================
// class definitions
// ===========================================================================
class AGCity {
public:
    AGCity(RONet* net) :
        statData(AGDataAndStatistics::getDataAndStatistics()),
        net(net),
        streetsCompleted(false),
        myValidBusLinesChecked(false),
        myHasValidBusLines(false) {};

    /**
     * generates streets: complete the "streets" vector using the DataAndStat's map edges.
     */
    void completeStreets();
    void generateWorkPositions();
    void completeBusLines();
    //void generateSchools();
    void generatePopulation();
    void schoolAllocation();
    void workAllocation();
    void carAllocation();

    /**
     * manipulation functions
     */
    const AGStreet& getStreet(const std::string& edge);
    /**
     * returns a random street
     */
    const AGStreet& getRandomStreet() const;

    /// @brief Returns whether a directed path exists from 'from' to 'to' for the given vehicle class
    bool isConnected(const AGStreet& from, const AGStreet& to, SUMOVehicleClass vClass = SVC_PASSENGER) const;

    /// @brief Returns whether a trip from 'from' to 'to' (including same-edge position order) is valid
    bool isConnected(const AGPosition& from, const AGPosition& to, SUMOVehicleClass vClass = SVC_PASSENGER) const;

    /// @brief Returns whether both directions between 'from' and 'to' are routable
    bool isRoundTripValid(const AGPosition& from, const AGPosition& to, SUMOVehicleClass vClass = SVC_PASSENGER) const;

    /// @brief Returns whether a non-empty directed cycle from 'street' back to itself exists
    bool canLoop(const AGStreet& street, SUMOVehicleClass vClass = SVC_PASSENGER) const;

    /// @brief Returns whether a trip sequence dep -> via... -> arr is valid for the given vehicle class
    bool isEdgeSequenceValid(const AGPosition& dep, const std::list<AGPosition>& via,
                             const AGPosition& arr, SUMOVehicleClass vClass) const;

    /// @brief Returns whether all passenger streets form one strongly connected loopable component
    bool isPassengerNetworkStronglyConnected() const;

    /// @brief Returns whether the position matches one of the configured city gates
    bool isCityGate(const AGPosition& pos) const;

    /// @brief Returns whether a car trip from home to dest is routable (round trip, or one-way to a city gate)
    bool isCarReachable(const AGPosition& home, const AGPosition& dest) const;

    /// @brief Returns whether at least one configured bus line has a valid connected route for buses
    bool hasValidBusLines() const;

    /// @brief Returns a random passenger street mutually reachable with origin, or nullptr if none exists
    const AGStreet* getRandomReachableStreet(const AGStreet& origin) const;

    /// @brief Returns a random pair of passenger positions with a valid directed path from dep to arr
    std::pair<AGPosition, AGPosition> getRandomConnectedPair() const;

    /// @brief Returns the index of a reachable city gate (incoming: gate -> target, outgoing: target -> gate), or -1
    int getReachableCityGate(const AGPosition& target, bool incoming) const;

    /// @brief Returns whether at least one city gate can reach (incoming=true) or be reached from (incoming=false) target
    bool hasReachableCityGate(const AGPosition& target, bool incoming) const;

    AGDataAndStatistics& statData;
    std::vector<AGStreet*> streets;
    std::vector<AGStreet*> passengerStreets;
    std::vector<AGWorkPosition> workPositions;
    std::list<AGSchool> schools;
    std::list<AGBusLine> busLines;
    std::list<AGHousehold> households;
    std::vector<AGPosition> cityGates;
    std::list<AGAdult> peopleIncoming;

private:
    AGSchool closestSchoolTo(AGPosition pos);
    /**
     * generates workpositions on the city's gates (entrances) for the outgoing work traffic.
     */
    void generateOutgoingWP();
    /**
     * generates people from outside the city for incoming traffic generation
     */
    void generateIncomingPopulation();

    struct Connectivity {
        std::vector<int> scc;
        std::vector<int> sccSize;
        std::vector<bool> selfLoop;
        std::vector<int> wcc;
        std::vector<std::vector<int> > dagAdj;
        mutable std::map<std::pair<int, int>, bool> dagReachCache;
        std::vector<std::vector<const AGStreet*> > sccPassengerStreets;
        bool allPassengerStronglyConnected = false;
        bool built = false;
    };

    const Connectivity& getConnectivity(SUMOVehicleClass vClass) const;

    // @brief network of the city
    RONet* net;
    /**
     * false until the function completeStreets is called
     * this function completes streets and turn this parameter to true
     */
    bool streetsCompleted;

    int nbrCars;

    mutable std::map<SUMOVehicleClass, Connectivity> myConnectivity;
    mutable bool myValidBusLinesChecked;
    mutable bool myHasValidBusLines;

private:
    /// @brief invalidated assignment operator
    AGCity& operator=(const AGCity&);
};
