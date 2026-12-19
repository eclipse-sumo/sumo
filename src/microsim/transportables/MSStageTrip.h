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
/// @file    MSStageTrip.h
/// @author  Michael Behrisch
/// @author  Jakob Erdmann
/// @date    Wed, 1 Jun 2022
///
// An intermodal routing request (to be transformed into a sequence of walks and rides)
/****************************************************************************/
#pragma once
#include <config.h>

#include <memory>

#include <microsim/transportables/MSStage.h>
#ifndef THREAD_POOL
#ifdef HAVE_FOX
#include <utils/foxtools/MFXWorkerThread.h>
#endif
#endif


// ===========================================================================
// class declarations
// ===========================================================================
class MSTransportable;
class MSEdge;
class MSLane;
class MSNet;
class MSStoppingPlace;
class MSVehicleControl;
class OutputDevice;

/**
* A "placeholder" stage storing routing info which will result in real stages when routed
*/
class MSStageTrip : public MSStage {
public:
    /// constructor
    MSStageTrip(const MSEdge* origin, MSStoppingPlace* fromStop,
                const MSEdge* destination, MSStoppingPlace* toStop,
                const SUMOTime duration, const SVCPermissions modeSet,
                const std::string& vTypes, const double speed, const double walkFactor,
                const std::string& group,
                const double departPosLat, const bool hasArrivalPos, const double arrivalPos);

    /// destructor
    virtual ~MSStageTrip();

    MSStage* clone() const;

    const MSEdge* getEdge() const;

    MSStoppingPlace* getOriginStop() const {
        return myOriginStop;
    }

    double getEdgePos(SUMOTime now) const;

    Position getPosition(SUMOTime now) const;

    double getAngle(SUMOTime now) const;

    double getDistance() const {
        // invalid
        return -1;
    }

    std::string getStageDescription(const bool isPerson) const {
        UNUSED_PARAMETER(isPerson);
        return "trip";
    }

    std::string getOriginDescription() const;
    std::string getDestinationDescription() const;

    std::string getStageSummary(const bool isPerson) const;

    const std::string reroute(SUMOTime time, MSTransportableRouter& router, MSTransportable* transportable,
                              MSStage* previous, const MSEdge* origin, const MSEdge* destination, std::vector<MSStage*>& stages);

    /// logs end of the step
    const std::string setArrived(MSNet* net, MSTransportable* transportable, SUMOTime now, const bool vehicleArrived);

    /// change origin for parking area rerouting
    void setOrigin(const MSEdge* origin, MSStoppingPlace* originStop, double departPos) {
        myOrigin = origin;
        myOriginStop = originStop;
        myDepartPos = departPos;
    }

    /// proceeds to the next step
    bool proceed(MSNet* net, MSTransportable* transportable, SUMOTime now, MSStage* previous);

    /** @brief Called on writing tripinfo output
    *
    * @param[in] os The stream to write the information into
    * @exception IOError not yet implemented
    */
    void tripInfoOutput(OutputDevice& os, const MSTransportable* const transportable) const {
        UNUSED_PARAMETER(os);
        UNUSED_PARAMETER(transportable);
    }

    /// @brief trip doesn't participate in plan summary
    SUMOTime getDuration() const {
        return 0;
    }

    SUMOTime getTravelTime() const {
        return 0;
    }

    /** @brief Called on writing vehroute output
    *
    * @param[in] os The stream to write the information into
    * @exception IOError not yet implemented
    */
    void routeOutput(const bool isPerson, OutputDevice& os, const bool withRouteLength, const MSStage* const previous, const bool withTiming, const bool saveState = false) const;

    /// @brief Whether the transportable is walking
    bool isWalk() const {
        return myModeSet == 0;
    }

private:
    /// the origin edge
    const MSEdge* myOrigin;

    /// the origin edge
    MSStoppingPlace* myOriginStop;

    /// the time the trip should take (applies to only walking)
    SUMOTime myDuration;

    /// @brief The allowed modes of transportation
    const SVCPermissions myModeSet;

    /// @brief The possible vehicles to use
    const std::string myVTypes;

    /// @brief The walking speed
    const double mySpeed;

    /// @brief The factor to apply to walking durations
    const double myWalkFactor;

    /// @brief The depart position
    double myDepartPos;

    /// @brief The lateral depart position
    const double myDepartPosLat;

    /// @brief whether an arrivalPos was in the input
    const bool myHaveArrivalPos;

    // Routing is prepared on the simulation thread before using a worker.
    struct RoutingQuery;
    void prepareRouting(MSVehicleControl& vehControl, MSTransportable* transportable, MSStage* previous,
                        const MSEdge* origin, const MSEdge* destination, SUMOTime time);
    void computeRoute(MSTransportableRouter& router, const MSTransportable* transportable);
    const std::string applyRoute(MSTransportable* transportable, std::vector<MSStage*>& stages);

    MSStage* myPreviousStage = nullptr;
    SUMOTime myRoutingTime = 0;
    std::unique_ptr<RoutingQuery> myRouting;
    SUMOVehicle* myVehicleToAdd = nullptr;

private:
    /// @brief Invalidated copy constructor.
    MSStageTrip(const MSStageTrip&);

    /// @brief Invalidated assignment operator.
    MSStageTrip& operator=(const MSStageTrip&);

#ifndef THREAD_POOL
#ifdef HAVE_FOX
public:
    /// @brief Prepare the candidate vehicles on the simulation thread.
    void prepareRouting(MSNet* net, MSTransportable* transportable);

    /// @brief Create a worker task for this prepared query.
    std::unique_ptr<MFXWorkerThread::Task> createRoutingTask(const MSTransportable* transportable);

    /// @brief Release candidate vehicles after a failed batch.
    void cancelRouting();

private:
    /**
     * @class TripRoutingTask
     * @brief Computes the intermodal route for a transportable in a worker thread
     */
    class TripRoutingTask : public MFXWorkerThread::Task {
    public:
        TripRoutingTask(MSStageTrip& stage, const MSTransportable* transportable)
            : myStage(stage), myTransportable(transportable) {}
        void run(MFXWorkerThread* context);
    private:
        MSStageTrip& myStage;
        const MSTransportable* const myTransportable;
        TripRoutingTask& operator=(const TripRoutingTask&) = delete;
    };
#endif
#endif

};
