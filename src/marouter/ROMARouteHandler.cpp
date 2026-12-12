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

#include <utils/common/FileHelpers.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/StringUtils.h>
#include <utils/common/ToString.h>
#include <utils/options/OptionsCont.h>
#include <utils/vehicle/SUMOVTypeParameter.h>
#include <utils/vehicle/SUMOVehicleParameter.h>
#include <utils/vehicle/SUMOVehicleParserHelper.h>
#include <od/ODMatrix.h>
#include <router/ROEdge.h>
#include <router/RONet.h>
#include "ROMARouteHandler.h"


// ===========================================================================
// method definitions
// ===========================================================================
ROMARouteHandler::ROMARouteHandler(ODMatrix& matrix, RONet& net) :
    SUMOSAXHandler(""),
    myMatrix(matrix),
    myNet(net),
    myVehicleParameter(nullptr),
    myCurrentVType(nullptr),
    myCurrentVTypeDistribution(nullptr),
    myIgnoreTaz(OptionsCont::getOptions().getBool("ignore-taz")),
    myKeepVTypeDist(OptionsCont::getOptions().getBool("keep-vtype-distributions")),
    myScale(OptionsCont::getOptions().getFloat("scale")),
    myNumLoaded(0),
    myErrorOutput(OptionsCont::getOptions().getBool("ignore-errors") ? MsgHandler::getWarningInstance() : MsgHandler::getErrorInstance()) {
    if (OptionsCont::getOptions().isSet("taz-param")) {
        myTazParamKeys = OptionsCont::getOptions().getStringVector("taz-param");
    }
}


ROMARouteHandler::~ROMARouteHandler() {
    delete myVehicleParameter;
    delete myCurrentVType;
    delete myCurrentVTypeDistribution;
}


void
ROMARouteHandler::addVTypeRef(const std::string& refId, const double prob) {
    const RandomDistributor<SUMOVTypeParameter*>* const dist = myNet.getVTypeDistribution(refId);
    if (dist != nullptr) {
        const double distProb = (prob >= 0 ? prob : 1.) / dist->getOverallProb();
        std::vector<double>::const_iterator probIt = dist->getProbs().begin();
        for (SUMOVTypeParameter* const type : dist->getVals()) {
            myCurrentVTypeDistribution->add(type, distProb * *probIt);
            probIt++;
        }
    } else if (!myNet.knowsVType(refId)) {
        myErrorOutput->inform("Unknown vehicle type '" + refId + "' in distribution '" + myCurrentVTypeDistributionID + "'.");
    } else {
        SUMOVTypeParameter* const type = myNet.getVehicleTypeSecure(refId);
        myCurrentVTypeDistribution->add(type, prob >= 0 ? prob : type->defaultProbability);
    }
}


void
ROMARouteHandler::myStartElement(int element, const SUMOSAXAttributes& attrs) {
    if (element == SUMO_TAG_TRIP || element == SUMO_TAG_VEHICLE || element == SUMO_TAG_FLOW) {
        delete myVehicleParameter;
        myVehicleParameter = (element == SUMO_TAG_FLOW
                              ? SUMOVehicleParserHelper::parseFlowAttributes(SUMO_TAG_FLOW, attrs, true, true, 0, TIME2STEPS(3600))
                              : SUMOVehicleParserHelper::parseVehicleAttributes(element, attrs, true));
        if (!myVehicleParameter->wasSet(VEHPARS_FROM_TAZ_SET) || myIgnoreTaz) {
            if (attrs.hasAttribute(SUMO_ATTR_FROM)) {
                myVehicleParameter->fromTaz = attrs.getString(SUMO_ATTR_FROM);
            } else if (attrs.hasAttribute(SUMO_ATTR_FROM_JUNCTION)) {
                myVehicleParameter->fromTaz = attrs.getString(SUMO_ATTR_FROM_JUNCTION) + "-source";
            }
        }
        if (!myVehicleParameter->wasSet(VEHPARS_TO_TAZ_SET) || myIgnoreTaz) {
            if (attrs.hasAttribute(SUMO_ATTR_TO)) {
                myVehicleParameter->toTaz = attrs.getString(SUMO_ATTR_TO);
            } else if (attrs.hasAttribute(SUMO_ATTR_TO_JUNCTION)) {
                myVehicleParameter->toTaz = attrs.getString(SUMO_ATTR_TO_JUNCTION) + "-sink";
            }
        }
    } else if (element == SUMO_TAG_VTYPE) {
        delete myCurrentVType;
        myCurrentVType = nullptr;
        if (attrs.hasAttribute(SUMO_ATTR_REFID) && !attrs.hasAttribute(SUMO_ATTR_ID)) {
            bool ok = true;
            const std::string refId = attrs.get<std::string>(SUMO_ATTR_REFID, nullptr, ok);
            const double prob = attrs.getOpt<double>(SUMO_ATTR_PROB, refId.c_str(), ok, -1);
            if (ok && myCurrentVTypeDistribution != nullptr) {
                addVTypeRef(refId, prob);
            }
        } else {
            const std::string refId = attrs.getStringSecure(SUMO_ATTR_REFID, "");
            const SUMOVTypeParameter* refType = nullptr;
            if (refId != "") {
                if (!myNet.knowsVType(refId)) {
                    myErrorOutput->inform(TLF("Unknown vehicle type '%'.", refId));
                } else {
                    refType = myNet.getVehicleTypeSecure(refId);
                }
            }
            myCurrentVType = SUMOVehicleParserHelper::beginVTypeParsing(attrs, true, getFileName(), refType);
        }
    } else if (element == SUMO_TAG_VTYPE_DISTRIBUTION) {
        delete myCurrentVTypeDistribution;
        myCurrentVTypeDistribution = nullptr;
        bool ok = true;
        myCurrentVTypeDistributionID = attrs.get<std::string>(SUMO_ATTR_ID, nullptr, ok);
        if (ok) {
            myCurrentVTypeDistribution = new RandomDistributor<SUMOVTypeParameter*>();
            if (attrs.hasAttribute(SUMO_ATTR_VTYPES)) {
                std::vector<double> probs;
                if (attrs.hasAttribute(SUMO_ATTR_PROBS)) {
                    for (const std::string& p : attrs.get<std::vector<std::string> >(SUMO_ATTR_PROBS, myCurrentVTypeDistributionID.c_str(), ok)) {
                        probs.push_back(StringUtils::toDoubleSecure(p, 1.0));
                    }
                }
                int probIndex = 0;
                for (const std::string& typeID : attrs.get<std::vector<std::string> >(SUMO_ATTR_VTYPES, myCurrentVTypeDistributionID.c_str(), ok)) {
                    const double prob = (int)probs.size() > probIndex ? probs[probIndex] : -1;
                    addVTypeRef(typeID, prob);
                    probIndex++;
                }
                if (!probs.empty() && probIndex != (int)probs.size()) {
                    WRITE_WARNING("Got " + toString(probs.size()) + " probabilities for " + toString(probIndex) +
                                  " types in vTypeDistribution '" + myCurrentVTypeDistributionID + "'");
                }
            }
        }
    } else if (element == SUMO_TAG_PARAM) {
        if (myCurrentVType != nullptr) {
            bool ok = true;
            const std::string key = attrs.get<std::string>(SUMO_ATTR_KEY, nullptr, ok);
            if (ok && !key.empty()) {
                std::string val = attrs.hasAttribute(SUMO_ATTR_VALUE) ? attrs.getString(SUMO_ATTR_VALUE) : "";
                if (key == "device.toc.file" || key == "device.ssm.file") {
                    val = FileHelpers::checkForRelativity(val, getFileName());
                }
                myCurrentVType->setParameter(key, val);
            }
        } else if (myVehicleParameter != nullptr && !myTazParamKeys.empty()) {
            if (attrs.getString(SUMO_ATTR_KEY) == myTazParamKeys[0]) {
                myVehicleParameter->fromTaz = attrs.getString(SUMO_ATTR_VALUE);
                myVehicleParameter->parametersSet |= VEHPARS_FROM_TAZ_SET;
            }
            if (myTazParamKeys.size() > 1 && attrs.getString(SUMO_ATTR_KEY) == myTazParamKeys[1]) {
                myVehicleParameter->toTaz = attrs.getString(SUMO_ATTR_VALUE);
                myVehicleParameter->parametersSet |= VEHPARS_TO_TAZ_SET;
            }
        }
    } else if (myCurrentVType != nullptr) {
        WRITE_WARNINGF(TL("Defining car-following parameters in a nested element is deprecated in vType '%', use attributes instead!"), myCurrentVType->id);
        if (!SUMOVehicleParserHelper::parseCFMParams(myCurrentVType, (SumoXMLTag)element, attrs, true)) {
            throw ProcessError(TL("Invalid parsing embedded VType"));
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
                if (!myKeepVTypeDist && myNet.getVTypeDistribution(veh.vtypeid) != nullptr) {
                    const SUMOVTypeParameter* const type = myNet.getVehicleTypeSecure(veh.vtypeid);
                    if (type != nullptr) {
                        veh.vtypeid = type->id;
                    }
                }
                myMatrix.add(veh,
                             !myVehicleParameter->wasSet(VEHPARS_FROM_TAZ_SET) || myIgnoreTaz,
                             !myVehicleParameter->wasSet(VEHPARS_TO_TAZ_SET) || myIgnoreTaz);
                depart += departOffset;
            }
        }
        delete myVehicleParameter;
        myVehicleParameter = nullptr;
    } else if (element == SUMO_TAG_VTYPE) {
        if (myCurrentVType != nullptr) {
            if (myNet.addVehicleType(myCurrentVType)) {
                if (myCurrentVTypeDistribution != nullptr) {
                    myCurrentVTypeDistribution->add(myCurrentVType, myCurrentVType->defaultProbability);
                }
            }
            myCurrentVType = nullptr;
        }
    } else if (element == SUMO_TAG_VTYPE_DISTRIBUTION) {
        if (myCurrentVTypeDistribution != nullptr) {
            if (myCurrentVTypeDistribution->getOverallProb() == 0) {
                delete myCurrentVTypeDistribution;
                myErrorOutput->inform("Vehicle type distribution '" + myCurrentVTypeDistributionID + "' is empty.");
            } else if (!myNet.addVTypeDistribution(myCurrentVTypeDistributionID, myCurrentVTypeDistribution)) {
                myErrorOutput->inform("Another vehicle type (or distribution) with the id '" + myCurrentVTypeDistributionID + "' exists.");
            }
            myCurrentVTypeDistribution = nullptr;
        }
    }
}


/****************************************************************************/
