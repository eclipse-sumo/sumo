/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2013-2026 German Aerospace Center (DLR) and others.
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
/// @file    MSDevice_FCD.h
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @date    11.06.2013
///
// A device which records floating car data
/****************************************************************************/
#pragma once
#include <config.h>

#include "MSVehicleDevice.h"
#include <microsim/MSVehicle.h>
#include <utils/common/SUMOTime.h>
#include <utils/shapes/SUMOPolygon.h>

// ===========================================================================
// class declarations
// ===========================================================================
class SUMOVehicle;
class SUMOTrafficObject;


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class MSDevice_FCD
 * @brief A device which collects info on the vehicle trip (mainly on departure and arrival)
 *
 * Each device collects departure time, lane and speed and the same for arrival.
 *
 * @see MSDevice
 */
class MSDevice_FCD : public MSVehicleDevice {
public:
    /** @brief Inserts MSDevice_FCD-options
     * @param[filled] oc The options container to add the options to
     */
    static void insertOptions(OptionsCont& oc);

    /** @brief Build devices for the given vehicle, if needed
     *
     * The options are read and evaluated whether a FCD-device shall be built
     *  for the given vehicle.
     *
     * The built device is stored in the given vector.
     *
     * @param[in] v The vehicle for which a device may be built
     * @param[filled] into The vector to store the built device in
     */
    static void buildVehicleDevices(SUMOVehicle& v, std::vector<MSVehicleDevice*>& into);

public:
    /// @brief Destructor.
    ~MSDevice_FCD();

    bool notifyEnter(SUMOTrafficObject& /*veh*/, MSMoveReminder::Notification /*reason*/, const MSLane* /*enteredLane*/) {
        return false;
    }

    void saveState(OutputDevice& /* out */) const {
    }

    /// @brief return the name for this type of device
    const std::string deviceName() const {
        return "fcd";
    }

    static inline SUMOTime getBegin() {
        return myBegin;
    }

    static inline SUMOTime getPeriod() {
        return myPeriod;
    }

    static inline bool useGeo() {
        return myUseGeo;
    }

    static inline bool useUTM() {
        return myUseUTM;
    }

    static inline double getMaxLeaderDistance() {
        return myMaxLeaderDistance;
    }

    static inline const std::vector<std::string>& getParamsToWrite() {
        return myParamsToWrite;
    }

    static inline double getRadius() {
        return myRadius;
    }

    static inline const std::set<const MSEdge*>& getEdgeFilter() {
        return myEdgeFilter;
    }

    /// @brief The selected edges in the network's iteration order
    static inline const std::vector<MSEdge*>& getOrderedEdgeFilter() {
        return myOrderedEdgeFilter;
    }

    static inline const SumoXMLAttrMask& getWrittenAttributes() {
        return myWrittenAttributes;
    }

    static inline bool skipEmpty() {
        return mySkipEmpty;
    }

    /// @brief initialize edge filter and attribute mask (once)
    static void initOnce();

    /// @brief resets the edge filter
    static void cleanup();

    /// @brief checks if in polygon
    static bool shapeFilter(const SUMOTrafficObject* veh);

    /// @brief is there a filter based on shapes?
    inline static bool hasShapeFilter() {
        return myShapeFilterDesired;
    }

private:
    /** @brief Constructor
     *
     * @param[in] holder The vehicle that holds this device
     * @param[in] id The ID of the device
     */
    MSDevice_FCD(SUMOVehicle& holder, const std::string& id);

    /// @brief begin time
    static SUMOTime myBegin;
    static SUMOTime myPeriod;
    static bool myUseGeo;
    static bool myUseUTM;
    static double myMaxLeaderDistance;
    static std::vector<std::string> myParamsToWrite;
    static double myRadius;

    /// @brief edge filter for FCD output
    static std::set<const MSEdge*> myEdgeFilter;
    static std::vector<MSEdge*> myOrderedEdgeFilter;
    static bool myEdgeFilterInitialized;

    /// @brief polygon spatial filter for FCD output
    static std::vector<PositionVector> myShape4Filters;
    static bool myShapeFilterInitialized;
    static bool myShapeFilterDesired;

    /// @brief bit mask for checking attributes to be written
    static SumoXMLAttrMask myWrittenAttributes;
    static SumoXMLAttrMask getDefaultMask();

    /// @brief whether time steps without vehicles will generate output
    static bool mySkipEmpty;

private:
    /// @brief Invalidated copy constructor.
    MSDevice_FCD(const MSDevice_FCD&);

    /// @brief Invalidated assignment operator.
    MSDevice_FCD& operator=(const MSDevice_FCD&);

    static void buildShapeFilter();


};
