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
/// @file    MSLaneParameterTrigger.cpp
/// @author  Mark Colley
/// @date    Dec 2026
///
// Changes a generic parameter of a set of lanes at given times
/****************************************************************************/
#include <config.h>

#include <utils/common/MsgHandler.h>
#include <utils/common/SUMOXMLDefinitions.h>
#include <utils/common/WrappingCommand.h>
#include <microsim/MSEventControl.h>
#include <microsim/MSLane.h>
#include <microsim/MSNet.h>
#include "MSLaneParameterTrigger.h"


// ===========================================================================
// static members
// ===========================================================================
std::vector<std::unique_ptr<MSLaneParameterTrigger> > MSLaneParameterTrigger::myInstances;


// ===========================================================================
// method definitions
// ===========================================================================
MSLaneParameterTrigger::MSLaneParameterTrigger(const std::string& id,
        const std::vector<MSLane*>& lanes,
        const std::string& key) :
    Named(id),
    SUMOSAXHandler(),
    myLanes(lanes),
    myKey(key),
    myNextStep(0) {
    for (const MSLane* const lane : myLanes) {
        myLoadedValues.push_back(std::make_pair(lane->hasParameter(myKey), lane->getParameter(myKey, "")));
    }
    myInstances.emplace_back(this);
}


void
MSLaneParameterTrigger::cleanup() {
    myInstances.clear();
}


void
MSLaneParameterTrigger::clearState(SUMOTime time) {
    // reverse order because an instance may have changed a parameter before the next one was loaded
    for (auto it = myInstances.rbegin(); it != myInstances.rend(); ++it) {
        const MSLaneParameterTrigger& trigger = **it;
        if (trigger.myNextStep == 0) {
            continue;
        }
        for (int i = 0; i < (int)trigger.myLanes.size(); i++) {
            if (trigger.myLoadedValues[i].first) {
                trigger.myLanes[i]->setParameter(trigger.myKey, trigger.myLoadedValues[i].second);
            } else {
                trigger.myLanes[i]->unsetParameter(trigger.myKey);
            }
        }
    }
    for (const auto& trigger : myInstances) {
        trigger->init(time);
    }
}


void
MSLaneParameterTrigger::myStartElement(int element, const SUMOSAXAttributes& attrs) {
    if (element != SUMO_TAG_STEP) {
        return;
    }
    bool ok = true;
    const SUMOTime time = attrs.getSUMOTimeReporting(SUMO_ATTR_TIME, getID().c_str(), ok);
    // the value may be empty (as for <param>) but must be given
    const std::string value = attrs.hasAttribute(SUMO_ATTR_VALUE)
                              ? attrs.getString(SUMO_ATTR_VALUE)
                              : attrs.get<std::string>(SUMO_ATTR_VALUE, getID().c_str(), ok);
    if (!ok) {
        return;
    }
    if (time < 0 || (!mySteps.empty() && mySteps.back().first > time)) {
        WRITE_ERRORF(TL("Invalid or unsorted time entry in variableParameter '%'."), getID());
        return;
    }
    if (!mySteps.empty() && mySteps.back().first == time) {
        WRITE_WARNINGF(TL("Time % was set twice for variableParameter '%'; replacing first entry."), time2string(time), getID());
        mySteps.back().second = value;
    } else {
        mySteps.push_back(std::make_pair(time, value));
    }
}


void
MSLaneParameterTrigger::myEndElement(int element) {
    if (element == SUMO_TAG_VARIABLE_PARAMETER) {
        init(MSNet::getInstance()->getCurrentTimeStep());
    }
}


void
MSLaneParameterTrigger::init(SUMOTime time) {
    myNextStep = 0;
    while (myNextStep < (int)mySteps.size() && mySteps[myNextStep].first < time) {
        apply(mySteps[myNextStep++].second);
    }
    if (myNextStep < (int)mySteps.size()) {
        MSNet::getInstance()->getBeginOfTimestepEvents()->addEvent(
            new WrappingCommand<MSLaneParameterTrigger>(this, &MSLaneParameterTrigger::executeStep),
            mySteps[myNextStep].first);
    }
}


SUMOTime
MSLaneParameterTrigger::executeStep(SUMOTime /* currentTime */) {
    apply(mySteps[myNextStep++].second);
    if (myNextStep < (int)mySteps.size()) {
        // MSEventControl adds the offset to the scheduled time (not to the current time)
        return mySteps[myNextStep].first - mySteps[myNextStep - 1].first;
    }
    return 0;
}


void
MSLaneParameterTrigger::apply(const std::string& value) {
    for (MSLane* const lane : myLanes) {
        lane->setParameter(myKey, value);
    }
}


/****************************************************************************/
