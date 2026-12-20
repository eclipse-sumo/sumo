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
/// @file    GUIDialog_VehicleStops.cpp
/// @author  Mark Colley
/// @date    Dec 2026
///
/// Dialog for displaying a vehicle's stops
/****************************************************************************/
#include <config.h>

#include <map>
#include <utils/common/ToString.h>
#include <utils/common/Translation.h>
#include <utils/gui/div/GUIDesigns.h>
#include <utils/gui/images/GUIIconSubSys.h>
#include "GUIDialog_VehicleStops.h"


// ===========================================================================
// method definitions
// ===========================================================================
#ifdef _MSC_VER
#pragma warning(push)
#pragma warning(disable: 4355) // mask warning about "this" in initializers
#endif
GUIDialog_VehicleStops::GUIDialog_VehicleStops(FXWindow* owner, const std::string& vehicleID,
        const std::vector<std::pair<SUMOVehicleParameter::Stop, const char*>>& stops,
        int nPastStops) :
    FXDialogBox(owner, TLF("Stops of vehicle '%'", vehicleID).c_str(), DECOR_ALL, 0, 0, 760, 320),
    GUIPersistentWindowPos(this, "DIALOG_VEHICLE_STOPS", true, 0, 0, 760, 320, 100) {
    std::vector<std::vector<std::pair<SumoXMLAttr, std::string>>> attributes;
    std::map<SumoXMLAttr, int> columns;
    for (const auto& stop : stops) {
        attributes.push_back(stop.first.getAttributes());
        for (const auto& attr : attributes.back()) {
            columns.emplace(attr.first, (int)columns.size() + 1);
        }
    }

    setIcon(GUIIconSubSys::getIcon(GUIIcon::APP_TABLE));
    FXVerticalFrame* content = new FXVerticalFrame(this, LAYOUT_FILL_X | LAYOUT_FILL_Y);
    FXTable* table = new FXTable(content, nullptr, 0, TABLE_COL_SIZABLE | LAYOUT_FILL_X | LAYOUT_FILL_Y);
    const int parametersColumn = (int)columns.size() + 1;
    table->setTableSize((int)stops.size(), parametersColumn + 1);
    table->setEditable(FALSE);
    table->setColumnText(0, TL("Status"));
    for (const auto& column : columns) {
        std::string val = toString(column.first);
        // shorten long attrs
        if (column.first == SUMO_ATTR_BOARDING_CLASSES) {
            val = "b.Cl.";
        } else if (column.first == SUMO_ATTR_UNBOARDING_CLASSES) {
            val = "unb.Cl.";
        }
        table->setColumnText(column.second, val.c_str());
    }
    table->setColumnText(parametersColumn, TL("Parameters"));
    for (int row = 0; row < (int)stops.size(); row++) {
        table->setRowText(row, toString(row - nPastStops).c_str());
        table->setItemText(row, 0, stops[row].second);
        for (const auto& attr : attributes[row]) {
            std::string val = attr.second.c_str();
            if (val.empty()) {
                // distinguish empty value from ungiven with a character sequence that would not typically occur
                val = "\"\"";
            }
            table->setItemText(row, columns.at(attr.first), val.c_str());
        }
        table->setItemText(row, parametersColumn, stops[row].first.getParametersStr("=", " | ").c_str());
    }
    table->fitColumnsToContents(0, parametersColumn + 1);
    FXHeader* header = table->getColumnHeader();
    for (int column = 0; column <= parametersColumn; column++) {
        const FXString label = header->getItemText(column);
        const int labelWidth = header->getFont()->getTextWidth(label.text(), label.length()) + 16;
        table->setColumnWidth(column, MAX2(table->getColumnWidth(column), labelWidth));
    }
    FXHorizontalFrame* buttons = new FXHorizontalFrame(content, GUIDesignHorizontalFrame);
    GUIDesigns::buildFXButton(buttons, TL("Close"), "", "", nullptr, this, FXDialogBox::ID_ACCEPT, GUIDesignButtonDialog);
    loadWindowPos();
}
#ifdef _MSC_VER
#pragma warning(pop)
#endif


void
GUIDialog_VehicleStops::open() {
    create();
    execute(PLACEMENT_DEFAULT);
}


/****************************************************************************/
