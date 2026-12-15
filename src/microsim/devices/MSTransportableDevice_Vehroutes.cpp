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
/// @file    MSTransportableDevice_Vehroutes.cpp
/// @author  Michael Behrisch
/// @author  Jakob Erdmann
/// @date    Mon, 15 Dec 2026
///
// A device which collects info on the transportable plan and stage changes
/****************************************************************************/
#include <config.h>

#include <utils/options/OptionsCont.h>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/common/iodevices/OutputDevice_String.h>
#include <utils/sysframe/XMLHelpers.h>
#include <microsim/MSNet.h>
#include <microsim/transportables/MSStageMoving.h>
#include <microsim/transportables/MSTransportable.h>
#include "MSTransportableDevice_Vehroutes.h"


// ===========================================================================
// method definitions
// ===========================================================================
// ---------------------------------------------------------------------------
// static initialisation methods
// ---------------------------------------------------------------------------
void
MSTransportableDevice_Vehroutes::insertOptions(OptionsCont& oc) {
    insertDefaultAssignmentOptions("vehroute", "Vehroutes Device", oc, true);
}


void
MSTransportableDevice_Vehroutes::buildDevices(MSTransportable& t, std::vector<MSTransportableDevice*>& into) {
    OptionsCont& oc = OptionsCont::getOptions();
    if (t.getParameter().hasParameter("has.vehroute.person-device")
            || t.getVehicleType().getParameter().hasParameter("has.vehroute.person-device")) {
        if (!t.getBoolParam("has.vehroute.person-device", false, true)) {
            return;
        }
        into.push_back(new MSTransportableDevice_Vehroutes(t, "vehroute_" + t.getID()));
        return;
    }
    if (equippedByDefaultAssignmentOptions(oc, "vehroute", t, oc.isSet("vehroute-output") || oc.isSet("personroute-output"), true)) {
        into.push_back(new MSTransportableDevice_Vehroutes(t, "vehroute_" + t.getID()));
    }
}


// ---------------------------------------------------------------------------
// MSTransportableDevice_Vehroutes-methods
// ---------------------------------------------------------------------------
MSTransportableDevice_Vehroutes::MSTransportableDevice_Vehroutes(MSTransportable& holder, const std::string& id) :
    MSTransportableDevice(holder, id) {
}


MSTransportableDevice_Vehroutes::~MSTransportableDevice_Vehroutes() {
    for (auto& entry : myRemovedStages) {
        for (RemovedStageEntry& removed : entry.second) {
            delete removed.stage;
        }
    }
}


bool
MSTransportableDevice_Vehroutes::addRemovedStage(const MSStage* prevStage, MSStage* stage, const MSEdge* edge, SUMOTime time, const std::string& reason) {
    if (OptionsCont::getOptions().getBool("vehroute-output.last-route")
            || stage->getStageType() == MSStageType::WAITING_FOR_DEPART
            || stage->getStageType() == MSStageType::ACCESS) {
        return false;
    }
    MSStage::StageReplaceInfo info;
    info.edge = edge;
    info.time = time;
    info.reason = reason;
    myRemovedStages[prevStage].push_back({stage, info});
    return true;
}


void
MSTransportableDevice_Vehroutes::addAbortedStage(const MSStage* stage, const MSEdge* edge, SUMOTime time, const std::string& reason) {
    if (OptionsCont::getOptions().getBool("vehroute-output.last-route")
            || stage->getStageType() == MSStageType::WAITING_FOR_DEPART
            || stage->getStageType() == MSStageType::ACCESS) {
        return;
    }
    MSStage::StageReplaceInfo info;
    info.edge = edge;
    info.time = time;
    info.reason = reason;
    if (stage->getStageType() == MSStageType::WALKING) {
        const MSStageMoving* moving = static_cast<const MSStageMoving*>(stage);
        if (moving->getRouteStep() >= moving->getRoute().begin() && moving->getRouteStep() < moving->getRoute().end()) {
            info.lastRouteIndex = (int)(moving->getRouteStep() - moving->getRoute().begin());
        }
    } else if (stage->getStageType() == MSStageType::DRIVING) {
        info.origDestination = stage->getDestination();
        info.origDestinationStop = stage->getDestinationStop();
        info.origArrivalPos = stage->unspecifiedArrivalPos() ? MSStage::ARRIVALPOS_UNSPECIFIED : stage->getArrivalPos();
    }
    myAbortedStages[stage] = info;
}


void
MSTransportableDevice_Vehroutes::writeOutput(MSDevice_Vehroutes::SortedRouteInfo& routeInfos) const {
    const OptionsCont& oc = OptionsCont::getOptions();
    if (routeInfos.routeOut == nullptr) {
        return;
    }
    if (oc.getBool("vehroute-output.sorted")) {
        const SUMOTime departure = oc.getBool("vehroute-output.intended-depart") ? myHolder.getParameter().depart : myHolder.getDeparture();
        OutputDevice_String od(1);
        writeOutput(od, oc.getBool("vehroute-output.route-length"));
        MSDevice_Vehroutes::writeSortedOutput(&routeInfos, departure, myHolder.getNumericalID(), od.getString());
    } else {
        writeOutput(*routeInfos.routeOut, oc.getBool("vehroute-output.route-length"));
    }
}


void
MSTransportableDevice_Vehroutes::writeOutput(OutputDevice& os, const bool withRouteLength) const {
    const std::string typeID = (
                                   (myHolder.isPerson() && myHolder.getVehicleType().getID() == DEFAULT_PEDTYPE_ID)
                                   || (myHolder.isContainer() && myHolder.getVehicleType().getID() == DEFAULT_CONTAINERTYPE_ID)) ? "" : myHolder.getVehicleType().getID();
    myHolder.getParameter().write(os, OptionsCont::getOptions(), myHolder.isPerson() ? SUMO_TAG_PERSON : SUMO_TAG_CONTAINER, typeID);
    if (myHolder.hasArrived()) {
        os.writeAttr("arrival", time2string(MSNet::getInstance()->getCurrentTimeStep()));
    }
    const MSStage* previous = nullptr;
    const bool withTiming = OptionsCont::getOptions().getBool("vehroute-output.exit-times");
    for (const MSStage* const stage : myHolder.getPlan()) {
        const auto abortedIt = myAbortedStages.find(stage);
        const MSStage::StageReplaceInfo* replaced = abortedIt != myAbortedStages.end() ? &abortedIt->second : nullptr;
        stage->routeOutput(myHolder.isPerson(), os, withRouteLength, previous, withTiming, false, replaced);
        writeRemovedStages(os, stage, withRouteLength, withTiming);
        previous = stage;
    }
    XMLHelpers::writeParams(os, myHolder.getParameter());
    os.closeTag();
    os.lf();
}


void
MSTransportableDevice_Vehroutes::writeRemovedStages(OutputDevice& os, const MSStage* prevStage, const bool withRouteLength, const bool withTiming) const {
    const auto it = myRemovedStages.find(prevStage);
    if (it != myRemovedStages.end()) {
        for (const RemovedStageEntry& entry : it->second) {
            entry.stage->routeOutput(myHolder.isPerson(), os, withRouteLength, prevStage, withTiming, false, &entry.info);
            writeRemovedStages(os, entry.stage, withRouteLength, withTiming);
        }
    }
}


/****************************************************************************/
