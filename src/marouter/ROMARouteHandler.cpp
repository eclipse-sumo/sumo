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
/// @file    ROMARouteHandler.cpp
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @author  Sascha Krieg
/// @author  Michael Behrisch
/// @date    Mon, 9 Jul 2001
///
// Parser and container for routes during their loading
/****************************************************************************/
#include <config.h>

#include <utils/common/MsgHandler.h>
#include <utils/options/OptionsCont.h>
#include <utils/vehicle/SUMOVehicleParameter.h>
#include <utils/vehicle/SUMOVehicleParserHelper.h>
#include <od/ODMatrix.h>
#include "ROMARouteHandler.h"


// ===========================================================================
// method definitions
// ===========================================================================
ROMARouteHandler::ROMARouteHandler(ODMatrix& matrix) :
    SUMOSAXHandler(""), myMatrix(matrix),
    myIgnoreTaz(OptionsCont::getOptions().getBool("ignore-taz")),
    myScale(OptionsCont::getOptions().getFloat("scale")),
    myNumLoaded(0) {
    if (OptionsCont::getOptions().isSet("taz-param")) {
        myTazParamKeys = OptionsCont::getOptions().getStringVector("taz-param");
    }
}


ROMARouteHandler::~ROMARouteHandler() {
}


SumoXMLAttr
ROMARouteHandler::readEndpoint(const SUMOSAXAttributes& attrs, bool origin) {
    const long long int tazFlag = origin ? VEHPARS_FROM_TAZ_SET : VEHPARS_TO_TAZ_SET;
    if (!myIgnoreTaz && myVehicleParameter->wasSet(tazFlag)) {
        return origin ? SUMO_ATTR_FROM_TAZ : SUMO_ATTR_TO_TAZ;
    }
    const SumoXMLAttr edgeAttribute = origin ? SUMO_ATTR_FROM : SUMO_ATTR_TO;
    const SumoXMLAttr junctionAttribute = origin ? SUMO_ATTR_FROM_JUNCTION : SUMO_ATTR_TO_JUNCTION;
    std::string& id = origin ? myVehicleParameter->fromTaz : myVehicleParameter->toTaz;
    myVehicleParameter->parametersSet &= ~tazFlag;
    if (attrs.hasAttribute(edgeAttribute)) {
        id = attrs.getString(edgeAttribute);
        return edgeAttribute;
    }
    if (attrs.hasAttribute(junctionAttribute)) {
        id = attrs.getString(junctionAttribute);
        return junctionAttribute;
    }
    return edgeAttribute;
}


void
ROMARouteHandler::myStartElement(int element, const SUMOSAXAttributes& attrs) {
    if (element == SUMO_TAG_TRIP || element == SUMO_TAG_VEHICLE || element == SUMO_TAG_FLOW) {
        myVehicleParameter = (element == SUMO_TAG_FLOW
                              ? SUMOVehicleParserHelper::parseFlowAttributes(SUMO_TAG_FLOW, attrs, true, true, 0, TIME2STEPS(3600))
                              : SUMOVehicleParserHelper::parseVehicleAttributes(element, attrs, true));
        myOriginAttribute = readEndpoint(attrs, true);
        myDestinationAttribute = readEndpoint(attrs, false);
    } else if (element == SUMO_TAG_PARAM && !myTazParamKeys.empty()) {
        if (attrs.getString(SUMO_ATTR_KEY) == myTazParamKeys[0]) {
            myVehicleParameter->fromTaz = attrs.getString(SUMO_ATTR_VALUE);
            myOriginAttribute = myIgnoreTaz ? SUMO_ATTR_FROM : SUMO_ATTR_FROM_TAZ;
            if (!myIgnoreTaz) {
                myVehicleParameter->parametersSet |= VEHPARS_FROM_TAZ_SET;
            }
        }
        if (myTazParamKeys.size() > 1 && attrs.getString(SUMO_ATTR_KEY) == myTazParamKeys[1]) {
            myVehicleParameter->toTaz = attrs.getString(SUMO_ATTR_VALUE);
            myDestinationAttribute = myIgnoreTaz ? SUMO_ATTR_TO : SUMO_ATTR_TO_TAZ;
            if (!myIgnoreTaz) {
                myVehicleParameter->parametersSet |= VEHPARS_TO_TAZ_SET;
            }
        }
    }
}


void
ROMARouteHandler::myEndElement(int element) {
    if (element == SUMO_TAG_TRIP || element == SUMO_TAG_VEHICLE || element == SUMO_TAG_FLOW) {
        if (myVehicleParameter->fromTaz == "" || myVehicleParameter->toTaz == "") {
            WRITE_WARNINGF(TL("No origin or no destination given, ignoring '%'!"), myVehicleParameter->id);
        } else {
            int quota = 1;
            SUMOTime departOffset = 0;
            if (element == SUMO_TAG_FLOW) {
                long long int flowSize = 1;
                double flowDur = STEPS2TIME(myVehicleParameter->repetitionEnd - myVehicleParameter->depart);
                if (myVehicleParameter->repetitionNumber != std::numeric_limits<long long int>::max()) {
                    flowSize = myVehicleParameter->repetitionNumber;
                } else if (myVehicleParameter->poissonRate > 0) {
                    flowSize = (long long int)(flowDur * myVehicleParameter->poissonRate);
                } else if (myVehicleParameter->repetitionProbability > 0) {
                    flowSize = (long long int)(flowDur * myVehicleParameter->repetitionProbability);
                }
                quota = (int)((double)flowSize * myScale + 0.5);
                myNumLoaded += flowSize;
                departOffset = TIME2STEPS(flowDur) / quota;
            } else {
                quota = getScalingQuota(myScale, myNumLoaded);
                myNumLoaded += 1;
            }
            SUMOTime depart = myVehicleParameter->depart;
            for (int i = 0; i < quota; i++) {
                SUMOVehicleParameter veh = *myVehicleParameter;
                veh.id = i == 0 ? myVehicleParameter->id : myVehicleParameter->id + "." + toString(i);
                veh.depart = depart;
                myMatrix.add(veh, myOriginAttribute, myDestinationAttribute);
                depart += departOffset;
            }
        }
        delete myVehicleParameter;
    }
}


/****************************************************************************/
