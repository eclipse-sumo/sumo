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
/// @file    GNEPreference.cpp
/// @author  Mark Colley
/// @date    Dec 2026
///
//
/****************************************************************************/
#include <config.h>

#include <atomic>

#include <utils/common/iodevices/OutputDevice.h>

#include "GNEPreference.h"


namespace {

std::string
nextPreferenceID() {
    static std::atomic<unsigned long long> nextID{0};
    const auto id = std::to_string(nextID++);
    // Netedit sorts additions by ID. Keep repeated preferences in input order.
    return "preference_" + std::string(20 - id.size(), '0') + id;
}

}


GNEPreference::GNEPreference(GNENet* net, FileBucket* fileBucket, const std::string& routingType,
                             const std::string& priority, std::optional<std::string> vehicleClasses,
                             std::optional<std::string> vehicleTypes) :
    GNEAdditional(nextPreferenceID(), net, SUMO_TAG_PREFERENCE, fileBucket, ""),
    myRoutingType(routingType),
    myPriority(priority),
    myVehicleClasses(std::move(vehicleClasses)),
    myVehicleTypes(std::move(vehicleTypes)) {
}


GNEMoveElement*
GNEPreference::getMoveElement() const {
    return nullptr;
}


Parameterised*
GNEPreference::getParameters() {
    return nullptr;
}


const Parameterised*
GNEPreference::getParameters() const {
    return nullptr;
}


void
GNEPreference::writeAdditional(OutputDevice& device) const {
    device.openTag(SUMO_TAG_PREFERENCE);
    device.writeAttr(SUMO_ATTR_ROUTINGTYPE, StringUtils::escapeXML(myRoutingType));
    device.writeAttr(SUMO_ATTR_PRIORITY, myPriority);
    if (myVehicleClasses.has_value()) {
        device.writeAttr(SUMO_ATTR_VCLASSES, StringUtils::escapeXML(*myVehicleClasses));
    }
    if (myVehicleTypes.has_value()) {
        device.writeAttr(SUMO_ATTR_VTYPES, StringUtils::escapeXML(*myVehicleTypes));
    }
    device.closeTag();
}


bool
GNEPreference::isAdditionalValid() const {
    return true;
}


std::string
GNEPreference::getAdditionalProblem() const {
    return "";
}


void
GNEPreference::fixAdditionalProblem() {
}


bool
GNEPreference::checkDrawMoveContour() const {
    return false;
}


void
GNEPreference::updateGeometry() {
}


Position
GNEPreference::getPositionInView() const {
    return Position::INVALID;
}


void
GNEPreference::updateCenteringBoundary(const bool /* updateGrid */) {
}


void
GNEPreference::splitEdgeGeometry(const double /* splitPosition */, const GNENetworkElement* /* originalElement */,
                                 const GNENetworkElement* /* newElement */, GNEUndoList* /* undoList */) {
}


std::string
GNEPreference::getParentName() const {
    return "";
}


void
GNEPreference::drawGL(const GUIVisualizationSettings& /* s */) const {
}


std::string
GNEPreference::getPopUpID() const {
    return getTagStr();
}


std::string
GNEPreference::getHierarchyName() const {
    return getTagStr() + ": " + myRoutingType;
}


std::string
GNEPreference::getAttribute(SumoXMLAttr key) const {
    if (key == SUMO_ATTR_ID) {
        return getMicrosimID();
    }
    return getCommonAttribute(key);
}


double
GNEPreference::getAttributeDouble(SumoXMLAttr key) const {
    return getCommonAttributeDouble(key);
}


Position
GNEPreference::getAttributePosition(SumoXMLAttr key) const {
    return getCommonAttributePosition(key);
}


PositionVector
GNEPreference::getAttributePositionVector(SumoXMLAttr key) const {
    return getCommonAttributePositionVector(key);
}


void
GNEPreference::setAttribute(SumoXMLAttr key, const std::string& value, GNEUndoList* undoList) {
    if (value != getAttribute(key)) {
        setCommonAttribute(key, value, undoList);
    }
}


bool
GNEPreference::isValid(SumoXMLAttr key, const std::string& value) {
    return isCommonAttributeValid(key, value);
}


void
GNEPreference::setAttribute(SumoXMLAttr key, const std::string& value) {
    setCommonAttribute(key, value);
}
