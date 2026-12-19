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
/// @file    GNEPreference.h
/// @author  Mark Colley
/// @date    Dec 2026
///
//
/****************************************************************************/
#pragma once
#include <config.h>

#include <optional>

#include "GNEAdditional.h"


/// @brief Non-visual routing preference loaded from an additional file.
class GNEPreference : public GNEAdditional {

public:
    GNEPreference(GNENet* net, FileBucket* fileBucket, const std::string& routingType,
                  const std::string& priority, std::optional<std::string> vehicleClasses,
                  std::optional<std::string> vehicleTypes);

    GNEMoveElement* getMoveElement() const override;
    Parameterised* getParameters() override;
    const Parameterised* getParameters() const override;

    void writeAdditional(OutputDevice& device) const override;
    bool isAdditionalValid() const override;
    std::string getAdditionalProblem() const override;
    void fixAdditionalProblem() override;

    bool checkDrawMoveContour() const override;
    void updateGeometry() override;
    Position getPositionInView() const override;
    void updateCenteringBoundary(const bool updateGrid) override;
    void splitEdgeGeometry(const double splitPosition, const GNENetworkElement* originalElement,
                           const GNENetworkElement* newElement, GNEUndoList* undoList) override;

    std::string getParentName() const override;
    void drawGL(const GUIVisualizationSettings& s) const override;
    std::string getPopUpID() const override;
    std::string getHierarchyName() const override;

    std::string getAttribute(SumoXMLAttr key) const override;
    double getAttributeDouble(SumoXMLAttr key) const override;
    Position getAttributePosition(SumoXMLAttr key) const override;
    PositionVector getAttributePositionVector(SumoXMLAttr key) const override;
    void setAttribute(SumoXMLAttr key, const std::string& value, GNEUndoList* undoList) override;
    bool isValid(SumoXMLAttr key, const std::string& value) override;

private:
    void setAttribute(SumoXMLAttr key, const std::string& value) override;

    const std::string myRoutingType;
    // Keep the original text so saving cannot round a small positive priority to zero.
    const std::string myPriority;
    const std::optional<std::string> myVehicleClasses;
    const std::optional<std::string> myVehicleTypes;
};
