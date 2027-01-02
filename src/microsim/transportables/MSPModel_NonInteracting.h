/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2014-2026 German Aerospace Center (DLR) and others.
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
/// @file    MSPModel_NonInteracting.h
/// @author  Jakob Erdmann
/// @date    Mon, 13 Jan 2014
///
// The pedestrian following model (prototype)
/****************************************************************************/
#pragma once
#include <config.h>

#include <string>
#include <map>
#include <vector>
#include <utils/common/SUMOTime.h>
#include <utils/common/Command.h>
#include "MSPerson.h"
#include "MSPModel.h"

// ===========================================================================
// class declarations
// ===========================================================================
class MSNet;
class MSLink;
class MSLane;
class MSJunction;


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class MSPModel_NonInteracting
 * @brief The pedestrian following model
 *
 */
class MSPModel_NonInteracting : public MSPModel {
public:

    /// @brief Constructor (it should not be necessary to construct more than one instance)
    MSPModel_NonInteracting(const OptionsCont& oc, MSNet* net);

    ~MSPModel_NonInteracting() override;

    /// @brief register the given transportable
    MSTransportableStateAdapter* add(MSTransportable* transportable, MSStageMoving* stage, SUMOTime now) override;

    /// @brief load the state of the given transportable
    MSTransportableStateAdapter* loadState(MSTransportable* transportable, MSStageMoving* stage, std::istringstream& in) override;

    /// @brief Resets pedestrians when quick-loading state
    void clearState() override;

    /// @brief remove the specified person from the pedestrian simulation
    void remove(MSTransportableStateAdapter* state) override;

    /// @brief return the number of pedestrians requesting this traffic light link
    int getSignalRequestCount(const MSLink* link) const;

    /// @brief whether movements on intersections are modelled
    bool usingInternalLanes() override {
        return false;
    }

    /// @brief return the number of active objects
    int getActiveNumber() override {
        return myNumActivePedestrians;
    }

    void registerArrived() {
        myNumActivePedestrians--;
    }

private:
    class PState;

    class MoveToNextEdge : public Command {
    public:
        MoveToNextEdge(MSTransportable* transportable, MSStageMoving& walk, MSPModel_NonInteracting* model) :
            myParent(walk), myTransportable(transportable), myModel(model) {}
        ~MoveToNextEdge() override;
        SUMOTime execute(SUMOTime currentTime) override;
        void abortWalk();
        void setState(PState* state) {
            myState = state;
        }
        void detachState() {
            myState = nullptr;
        }
        const MSTransportable* getTransportable() const {
            return myTransportable;
        }
        bool isWaitingForSignal() const {
            return myWaitingLink != nullptr;
        }
        SUMOTime getWaitingTime() const;
        void saveState(std::ostringstream& out, SUMOTime totalWaitingTime) const;
        SUMOTime loadState(std::istringstream& in);

    private:
        void findCrossings(double endPos, SUMOTime currentTime);
        void setWaitingLink(const MSLink* link);

        MSStageMoving& myParent;
        MSTransportable* myTransportable;
        MSPModel_NonInteracting* myModel;
        PState* myState = nullptr;
        std::vector<const MSLink*> myPendingCrossings;
        const MSLink* myWaitingLink = nullptr;
        SUMOTime myWaitingSince = -1;

    private:
        /// @brief Invalidated assignment operator.
        MoveToNextEdge& operator=(const MoveToNextEdge&);
    };


    /// @brief implementation of callbacks to retrieve various state information from the model
    class PState : public MSTransportableStateAdapter {
    public:
        PState(MoveToNextEdge* cmd, std::istringstream* in = nullptr);
        ~PState() override;

        /// @brief abstract methods inherited from PedestrianState
        /// @{
        /// @brief return the offset from the start of the current edge measured in its natural direction
        double getEdgePos(SUMOTime now) const override;
        int getDirection() const override;
        Position getPosition(const MSStageMoving& stage, SUMOTime now) const override;
        double getAngle(const MSStageMoving& stage, SUMOTime now) const override;
        SUMOTime getWaitingTime() const override;
        SUMOTime getTotalWaitingTime() const override;
        double getSpeed(const MSStageMoving& stage) const override;
        const MSEdge* getNextEdge(const MSStageMoving& stage) const override;
        /// @}

        /// @brief compute walking time on edge and update state members
        virtual SUMOTime computeDuration(const MSEdge* prev, const MSStageMoving& stage, SUMOTime currentTime);
        void setEdgePositions(const MSEdge* prev, const MSStageMoving& stage);
        double getEndPos() const {
            return myCurrentEndPos;
        }
        MoveToNextEdge* getCommand() const {
            return myCommand;
        }
        void detachCommand() {
            myCommand = nullptr;
        }
        void addWaitingTime(SUMOTime waitingTime) {
            myTotalWaitingTime += waitingTime;
        }

        SUMOTime getEventTime() const {
            return myLastEntryTime + myCurrentDuration;
        }

        /** @brief Saves the current state into the given stream
         */
        void saveState(std::ostringstream& out) override;

    protected:
        SUMOTime myLastEntryTime = 0;
        SUMOTime myCurrentDuration = 0;
        SUMOTime myTotalWaitingTime = 0;
        double myCurrentBeginPos = 0.;
        double myCurrentEndPos = 0.;
        MoveToNextEdge* myCommand;
    };


    class CState : public PState {
    public:
        CState(MoveToNextEdge* cmd, std::istringstream* in = nullptr);

        /// @brief the offset for computing container positions when being transhiped
        static const double LATERAL_OFFSET;

        /// @brief return the network coordinate of the container
        Position getPosition(const MSStageMoving& stage, SUMOTime now) const override;
        /// @brief return the direction in which the container heading to
        double getAngle(const MSStageMoving& stage, SUMOTime now) const override;
        /// @brief compute tranship time on edge and update state members
        SUMOTime computeDuration(const MSEdge* prev, const MSStageMoving& stage, SUMOTime currentTime) override;

    private:
        Position myCurrentBeginPosition;  //the position the container is moving from during its tranship stage
        Position myCurrentEndPosition;  //the position the container is moving to during its tranship stage
    };

private:
    /// @brief the net to which to issue moveToNextEdge commands
    MSNet* myNet;

    /// @brief the total number of active pedestrians
    int myNumActivePedestrians;

    /// @brief signal demand, independent of the link's pedestrian conflict tracking
    std::map<const MSLink*, int> mySignalRequests;

};
