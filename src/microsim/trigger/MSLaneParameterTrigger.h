/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
// This program and the accompanying materials are made available under the
// terms of the Eclipse Public License 2.0 which is available at
// https://www.eclipse.org/legal/epl-2.0/
// This Source Code may also be made available under the following Secondary
// Licenses when the conditions for such availability set forth in the Eclipse
// Public License 2.0 are satisfied: GNU General Public License, version 2
// or later which is available at
// https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
// SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later
/// @file    MSLaneParameterTrigger.h
/// @author  Mark Colley
/// @date    Dec 2026
///
// Changes a generic parameter of a set of lanes at given times
/****************************************************************************/
#pragma once
#include <config.h>

#include <memory>
#include <string>
#include <vector>
#include <utils/common/Named.h>
#include <utils/common/SUMOTime.h>
#include <utils/xml/SUMOSAXHandler.h>


// ===========================================================================
// class declarations
// ===========================================================================
class MSLane;


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class MSLaneParameterTrigger
 * @brief Sets a generic parameter of its lanes at the times of its steps (variableParameter)
 *
 * The steps are the child elements which the object parses itself.
 */
class MSLaneParameterTrigger : public Named, public SUMOSAXHandler {
public:
    /// @brief Constructor, the instance is kept until cleanup() is called
    MSLaneParameterTrigger(const std::string& id,
                           const std::vector<MSLane*>& lanes,
                           const std::string& key);

    /// @brief deletes all instances
    static void cleanup();

    /** @brief restarts all instances at the given time (called when loading a state or for a quick reload)
     *
     * The scheduled steps must have been removed from the event control before.
     */
    static void clearState(SUMOTime time);

protected:
    /// @name inherited from GenericSAXHandler
    //@{

    void myStartElement(int element, const SUMOSAXAttributes& attrs);

    void myEndElement(int element);
    //@}

private:
    /// @brief applies the steps before the given time and schedules the remaining ones
    void init(SUMOTime time);

    /// @brief sets the value of the current step and returns the offset to the next one
    SUMOTime executeStep(SUMOTime currentTime);

    /// @brief sets the given value on all lanes
    void apply(const std::string& value);

private:
    /// @brief the affected lanes
    const std::vector<MSLane*> myLanes;

    /// @brief the key of the parameter to set
    const std::string myKey;

    /// @brief whether each lane had the parameter before the first step and its value
    std::vector<std::pair<bool, std::string> > myLoadedValues;

    /// @brief the loaded steps, sorted by time
    std::vector<std::pair<SUMOTime, std::string> > mySteps;

    /// @brief the index of the next step to execute
    int myNextStep;

    /// @brief all instances in loading order
    static std::vector<std::unique_ptr<MSLaneParameterTrigger> > myInstances;

private:
    /// @brief Invalidated copy constructor.
    MSLaneParameterTrigger(const MSLaneParameterTrigger&) = delete;

    /// @brief Invalidated assignment operator.
    MSLaneParameterTrigger& operator=(const MSLaneParameterTrigger&) = delete;
};
