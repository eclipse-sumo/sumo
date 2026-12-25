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
/// @file    GNESpeedRestrictions.cpp
/// @author  Mark Colley
/// @date    Dec 2026
///
//
/****************************************************************************/
#include <config.h>

#include <atomic>

#include <utils/common/iodevices/OutputDevice.h>

#include "GNESpeedRestrictions.h"


namespace {

std::string
nextSpeedRestrictionID() {
    static std::atomic<unsigned long long> nextID{0};
    const auto id = std::to_string(nextID++);
    // Keep the order of repeated type definitions in the saved additional file.
    return "speedRestrictions_" + std::string(20 - id.size(), '0') + id;
}

}


GNESpeedRestrictions::GNESpeedRestrictions(GNENet* net, FileBucket* fileBucket, const std::string& type,
                                           std::vector<Restriction> restrictions) :
    GNEAdditional(nextSpeedRestrictionID(), net, SUMO_TAG_RESTRICTION, fileBucket, ""),
    myType(type),
    myRestrictions(std::move(restrictions)) {
}


GNEMoveElement*
GNESpeedRestrictions::getMoveElement() const {
    return nullptr;
}


Parameterised*
GNESpeedRestrictions::getParameters() {
    return nullptr;
}


const Parameterised*
GNESpeedRestrictions::getParameters() const {
    return nullptr;
}


void
GNESpeedRestrictions::writeAdditional(OutputDevice& device) const {
    device.openTag(SUMO_TAG_TYPE);
    device.writeAttr(SUMO_ATTR_ID, StringUtils::escapeXML(myType));
    for (const auto& restriction : myRestrictions) {
        device.openTag(SUMO_TAG_RESTRICTION);
        device.writeAttr(SUMO_ATTR_VCLASS, restriction.vehicleClass);
        device.writeAttr(SUMO_ATTR_SPEED, restriction.speed);
        device.closeTag();
    }
    device.closeTag();
}


bool
GNESpeedRestrictions::isAdditionalValid() const {
    return true;
}


std::string
GNESpeedRestrictions::getAdditionalProblem() const {
    return "";
}


void
GNESpeedRestrictions::fixAdditionalProblem() {
}


bool
GNESpeedRestrictions::checkDrawMoveContour() const {
    return false;
}


void
GNESpeedRestrictions::updateGeometry() {
}


Position
GNESpeedRestrictions::getPositionInView() const {
    return Position::INVALID;
}


void
GNESpeedRestrictions::updateCenteringBoundary(const bool /* updateGrid */) {
}


void
GNESpeedRestrictions::splitEdgeGeometry(const double /* splitPosition */, const GNENetworkElement* /* originalElement */,
                                 const GNENetworkElement* /* newElement */, GNEUndoList* /* undoList */) {
}


std::string
GNESpeedRestrictions::getParentName() const {
    return "";
}


void
GNESpeedRestrictions::drawGL(const GUIVisualizationSettings& /* s */) const {
}


std::string
GNESpeedRestrictions::getPopUpID() const {
    return getTagStr();
}


std::string
GNESpeedRestrictions::getHierarchyName() const {
    return getTagStr() + ": " + myType;
}


std::string
GNESpeedRestrictions::getAttribute(SumoXMLAttr key) const {
    if (key == SUMO_ATTR_ID) {
        return getMicrosimID();
    }
    return getCommonAttribute(key);
}


double
GNESpeedRestrictions::getAttributeDouble(SumoXMLAttr key) const {
    return getCommonAttributeDouble(key);
}


Position
GNESpeedRestrictions::getAttributePosition(SumoXMLAttr key) const {
    return getCommonAttributePosition(key);
}


PositionVector
GNESpeedRestrictions::getAttributePositionVector(SumoXMLAttr key) const {
    return getCommonAttributePositionVector(key);
}


void
GNESpeedRestrictions::setAttribute(SumoXMLAttr key, const std::string& value, GNEUndoList* undoList) {
    if (value != getAttribute(key)) {
        setCommonAttribute(key, value, undoList);
    }
}


bool
GNESpeedRestrictions::isValid(SumoXMLAttr key, const std::string& value) {
    return isCommonAttributeValid(key, value);
}


void
GNESpeedRestrictions::setAttribute(SumoXMLAttr key, const std::string& value) {
    setCommonAttribute(key, value);
}
