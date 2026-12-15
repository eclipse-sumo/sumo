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
/// @file    MSTransportableDevice_Vehroutes.h
/// @author  Michael Behrisch
/// @author  Jakob Erdmann
/// @date    Mon, 15 Dec 2026
///
// A device which collects info on the transportable plan and stage changes
/****************************************************************************/
#pragma once
#include <config.h>

#include <map>
#include <string>
#include <vector>
#include "MSTransportableDevice.h"
#include "MSDevice_Vehroutes.h"
#include <microsim/transportables/MSStage.h>


// ===========================================================================
// class declarations
// ===========================================================================
class MSEdge;
class OutputDevice;


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class MSTransportableDevice_Vehroutes
 * @brief A device which collects info on the transportable plan and aborted / removed stages
 *
 * @see MSTransportableDevice
 * @see MSDevice_Vehroutes
 */
class MSTransportableDevice_Vehroutes : public MSTransportableDevice {
public:
    /** @brief Inserts MSTransportableDevice_Vehroutes-options
     * @param[filled] oc The options container to add the options to
     */
    static void insertOptions(OptionsCont& oc);

    /** @brief Build devices for the given transportable, if needed
     * @param[in] t The transportable for which a device may be built
     * @param[filled] into The vector to store the built device in
     */
    static void buildDevices(MSTransportable& t, std::vector<MSTransportableDevice*>& into);

public:
    /// @brief Destructor.
    ~MSTransportableDevice_Vehroutes();

    /// @brief return the name for this type of device
    const std::string deviceName() const {
        return "vehroute";
    }

    /** @brief Saves the state of the device
     * @param[in] out The OutputDevice to write the information into
     */
    void saveState(OutputDevice& /* out */) const {
    }

    /** @brief Record a future stage removed from the transportable plan
     *
     * Takes ownership of stage if true is returned.
     *
     * @param[in] prevStage The stage immediately preceding the removed stage in the plan
     * @param[in] stage The removed stage
     * @param[in] edge The edge the transportable was on when the stage was removed
     * @param[in] time The simulation time of removal
     * @param[in] reason The reason for removal
     * @return Whether this device took ownership of stage
     */
    bool addRemovedStage(const MSStage* prevStage, MSStage* stage, const MSEdge* edge, SUMOTime time, const std::string& reason);

    /** @brief Record an active stage aborted before completion
     *
     * @param[in] stage The aborted stage (remains owned by the transportable plan)
     * @param[in] edge The edge the transportable was on when the stage was aborted
     * @param[in] time The simulation time of abort
     * @param[in] reason The reason for aborting
     */
    void addAbortedStage(const MSStage* stage, const MSEdge* edge, SUMOTime time, const std::string& reason);

    /** @brief Writes vehroute / personroute output using the configured sorting mode
     * @param[in,out] routeInfos The sorted output buffer and target stream
     */
    void writeOutput(MSDevice_Vehroutes::SortedRouteInfo& routeInfos) const;

    /** @brief Writes transportable route output into the given stream
     * @param[in] os The stream to write into
     * @param[in] withRouteLength Whether stage route lengths shall be written
     */
    void writeOutput(OutputDevice& os, const bool withRouteLength) const;

private:
    struct RemovedStageEntry {
        MSStage* stage;
        MSStage::StageReplaceInfo info;
    };

    /** @brief Constructor
     * @param[in] holder The transportable that holds this device
     * @param[in] id The ID of the device
     */
    MSTransportableDevice_Vehroutes(MSTransportable& holder, const std::string& id);

    /// @brief Recursively writes removed stages that originally followed prevStage
    void writeRemovedStages(OutputDevice& os, const MSStage* prevStage, const bool withRouteLength, const bool withTiming) const;

private:
    /// @brief Stages removed from myPlan, keyed by their immediate predecessor stage
    std::map<const MSStage*, std::vector<RemovedStageEntry> > myRemovedStages;

    /// @brief Replacement metadata for aborted stages that remain in myPlan
    std::map<const MSStage*, MSStage::StageReplaceInfo> myAbortedStages;

private:
    /// @brief Invalidated copy constructor.
    MSTransportableDevice_Vehroutes(const MSTransportableDevice_Vehroutes&) = delete;

    /// @brief Invalidated assignment operator.
    MSTransportableDevice_Vehroutes& operator=(const MSTransportableDevice_Vehroutes&) = delete;
};
