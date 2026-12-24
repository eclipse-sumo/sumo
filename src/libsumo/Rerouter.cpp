/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2017-2026 German Aerospace Center (DLR) and others.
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
/// @file    Rerouter.cpp
/// @author  Jakob Erdmann
/// @date    16.03.2020
///
// C++ TraCI client API implementation
/****************************************************************************/
#include <config.h>

#include <cmath>
#include <utils/common/StringUtils.h>
#include <utils/common/SUMOTime.h>
#include <utils/common/SUMOXMLDefinitions.h>
#include <utils/common/ToString.h>
#include <microsim/MSNet.h>
#include <microsim/MSEdge.h>
#include <microsim/MSRoute.h>
#include <microsim/trigger/MSTriggeredRerouter.h>
#include <libsumo/TraCIConstants.h>
#include "Helper.h"
#include "Rerouter.h"


namespace libsumo {
// ===========================================================================
// static member initializations
// ===========================================================================
SubscriptionResults Rerouter::mySubscriptionResults;
ContextSubscriptionResults Rerouter::myContextSubscriptionResults;


// ===========================================================================
// static member definitions
// ===========================================================================
std::vector<std::string>
Rerouter::getIDList() {
    MSNet::getInstance(); // just to check that we actually have a network
    std::vector<std::string> ids;
    for (const auto& item : MSTriggeredRerouter::getInstances()) {
        ids.push_back(item.first);
    }
    return ids;
}

int
Rerouter::getIDCount() {
    return (int)MSTriggeredRerouter::getInstances().size();
}


std::string
Rerouter::getParameter(const std::string& rerouterID, const std::string& param) {
    if (param == "probability") {
        return toString(getRerouter(rerouterID)->getProbability());
    }
    const std::string routeProbPrefix = toString(SUMO_TAG_ROUTE_PROB_REROUTE) + ".";
    if (StringUtils::startsWith(param, routeProbPrefix)) {
        MSTriggeredRerouter* r = getRerouter(rerouterID);
        const std::string routeID = param.substr(routeProbPrefix.size());
        if (routeID.empty()) {
            throw TraCIException("Invalid route id '' for parameter '" + param + "' for rerouter '" + rerouterID + "'");
        }
        const double prob = r->getRouteProbability(MSNet::getInstance()->getCurrentTimeStep(), routeID);
        if (prob < 0.) {
            return "";
        }
        return toString(prob);
    }
    return "";
}


LIBSUMO_GET_PARAMETER_WITH_KEY_IMPLEMENTATION(Rerouter)


void
Rerouter::setParameter(const std::string& rerouterID, const std::string& key, const std::string& value) {
    MSTriggeredRerouter* r = getRerouter(rerouterID);
    const std::string routeProbPrefix = toString(SUMO_TAG_ROUTE_PROB_REROUTE) + ".";
    if (key == "probability") {
        if (value.empty()) {
            r->setUserMode(false);
        } else {
            double prob;
            try {
                prob = StringUtils::toDouble(value);
            } catch (NumberFormatException&) {
                throw TraCIException("Invalid value '" + value + "' for parameter '" + key + "' for rerouter '" + rerouterID + "'");
            }
            if (prob < 0. || prob > 1.) {
                throw TraCIException("Invalid value '" + value + "' for parameter '" + key + "' for rerouter '" + rerouterID + "'");
            }
            r->setUserUsageProbability(prob);
            r->setUserMode(true);
        }
    } else if (StringUtils::startsWith(key, routeProbPrefix)) {
        const std::string routeID = key.substr(routeProbPrefix.size());
        if (routeID.empty()) {
            throw TraCIException("Invalid route id '' for parameter '" + key + "' for rerouter '" + rerouterID + "'");
        }
        double prob;
        try {
            prob = StringUtils::toDouble(value);
        } catch (const ProcessError&) {
            throw TraCIException("Invalid value '" + value + "' for parameter '" + key + "' for rerouter '" + rerouterID + "'");
        }
        if (prob < 0. || !std::isfinite(prob)) {
            throw TraCIException("Invalid value '" + value + "' for parameter '" + key + "' for rerouter '" + rerouterID + "'");
        }
        if (!MSRoute::hasRoute(routeID)) {
            throw TraCIException("Route '" + routeID + "' is not known");
        }
        const SUMOTime now = MSNet::getInstance()->getCurrentTimeStep();
        if (!r->setRouteProbability(now, MSRoute::dictionary(routeID), prob)) {
            throw TraCIException("No active interval for rerouter '" + rerouterID + "' at time " + time2string(now));
        }
    } else {
        throw TraCIException("Rerouter '" + rerouterID + "' does not support parameter '" + key + "'");
    }
}


LIBSUMO_SUBSCRIPTION_IMPLEMENTATION(Rerouter, REROUTER)


MSTriggeredRerouter*
Rerouter::getRerouter(const std::string& id) {
    MSNet::getInstance(); // just to check that we actually have a network
    const auto& instances = MSTriggeredRerouter::getInstances();
    const auto it = instances.find(id);
    if (it == instances.end()) {
        throw TraCIException("Rerouter '" + id + "' is not known");
    }
    return it->second;
}


std::shared_ptr<VariableWrapper>
Rerouter::makeWrapper() {
    return std::make_shared<Helper::SubscriptionWrapper>(handleVariable, mySubscriptionResults, myContextSubscriptionResults);
}


bool
Rerouter::handleVariable(const std::string& objID, const int variable, VariableWrapper* wrapper, tcpip::Storage* paramData) {
    switch (variable) {
        case TRACI_ID_LIST:
            return wrapper->wrapStringList(objID, variable, getIDList());
        case ID_COUNT:
            return wrapper->wrapInt(objID, variable, getIDCount());
        case libsumo::VAR_PARAMETER:
            paramData->readUnsignedByte();
            return wrapper->wrapString(objID, variable, getParameter(objID, paramData->readString()));
        case libsumo::VAR_PARAMETER_WITH_KEY:
            paramData->readUnsignedByte();
            return wrapper->wrapStringPair(objID, variable, getParameterWithKey(objID, paramData->readString()));
        default:
            return false;
    }
}

}


/****************************************************************************/
