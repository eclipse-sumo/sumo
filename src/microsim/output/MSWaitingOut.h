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
/// @file    MSWaitingOut.h
/// @author  Josh
/// @date    2026-12-14
///
// Output information about vehicle waiting episodes and their reasons
/****************************************************************************/
#pragma once
#include <config.h>

#include <map>
#include <mutex>
#include <string>
#include <vector>
#include <utils/common/SUMOTime.h>
#include <utils/vehicle/SUMOVehicle.h>


// ===========================================================================
// class declarations
// ===========================================================================
class OutputDevice;
class MSVehicle;
class MEVehicle;
class MESegment;


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class MSWaitingOut
 * @brief Records each waiting episode of vehicles along with its reason and blocker
 */
class MSWaitingOut {
public:
    /// @brief Static initialization
    static void init();

    /// @brief Returns whether waiting output is active
    static bool active() {
        return myInstance != nullptr;
    }

    /// @brief Static cleanup
    static void cleanup();

    /// @brief Returns the singleton instance
    static MSWaitingOut* getInstance() {
        return myInstance;
    }

    /// @brief Constructor
    MSWaitingOut(OutputDevice& dev);

    /// @brief Destructor
    virtual ~MSWaitingOut();

    /// @brief Record the start of a microscopic waiting episode
    void waitingStarted(const MSVehicle* veh, SUMOTime time, double vSafe);

    /// @brief Update an ongoing microscopic waiting episode
    void waitingContinued(const MSVehicle* veh, SUMOTime time, double vSafe);

    /// @brief Record the start of a mesoscopic waiting episode
    void waitingStartedMeso(const MEVehicle* veh, const MESegment* onSegment, const MESegment* toSegment, SUMOTime time);

    /// @brief Record a mesoscopic queuing episode behind a leader on the same segment
    void waitingQueuedMeso(const MEVehicle* veh, const MESegment* onSegment, SUMOTime started,
                           const std::string& reason, const std::string& blocker = "");

    /// @brief Record the end of an active waiting episode
    void waitingEnded(const SUMOVehicle* veh, SUMOTime time, bool simEnd = false);

    /// @brief Flush all completed waiting episodes buffered during the current step
    void flush();

    /// @brief Write waiting episodes that are still active at simulation end
    void generateOutputForUnfinished();

    /// @brief Clear tracked state on simulation state reset
    void clearState();

private:
    struct WaitingInfo {
        std::string id;
        std::string type;
        std::string laneOrEdge;
        bool isMeso = false;
        double pos = 0.;
        SUMOTime started = 0;
        SUMOTime lastWaitStep = 0;
        std::string reason;
        std::string blocker;
        std::string tl;
    };

    struct FinishedWaiting {
        WaitingInfo info;
        SUMOTime ended = 0;
        SUMOTime duration = 0;
        bool simEnd = false;
    };

    /// @brief Determine the primary waiting reason and optional blocker/tl for a microsim vehicle
    void determineReason(const MSVehicle* veh, double vSafe,
                         std::string& reason, std::string& blocker, std::string& tl) const;

    /// @brief Determine the primary waiting reason and optional blocker/tl for a mesosim vehicle
    void determineMesoReason(const MEVehicle* veh, const MESegment* onSegment, const MESegment* toSegment,
                             std::string& reason, std::string& blocker, std::string& tl) const;

    /// @brief Write a single waiting element to the output device
    void writeEntry(const FinishedWaiting& entry);

    std::map<const SUMOVehicle*, WaitingInfo, ComparatorNumericalIdLess> myWaiting;

    std::vector<FinishedWaiting> myPendingFinished;

    mutable std::mutex myMutex;

    OutputDevice& myDevice;

    static MSWaitingOut* myInstance;

    /// @brief Invalidated copy constructor
    MSWaitingOut(const MSWaitingOut&) = delete;

    /// @brief Invalidated assignment operator
    MSWaitingOut& operator=(const MSWaitingOut&) = delete;
};
