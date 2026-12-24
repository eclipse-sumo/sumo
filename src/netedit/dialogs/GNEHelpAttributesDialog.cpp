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
/// @file    GNEHelpAttributesDialog.cpp
/// @author  Pablo Alvarez Lopez
/// @date    Jul 2025
///
// Help dialog used in netedit
/****************************************************************************/

#include <netedit/GNETagProperties.h>
#include <netedit/elements/GNEAttributeCarrier.h>
#include <utils/common/SUMOVehicleClass.h>
#include <utils/common/StringUtils.h>
#include <utils/gui/div/GUIDesigns.h>
#include <utils/gui/windows/GUIAppEnum.h>

#include "GNEHelpAttributesDialog.h"

// ===========================================================================
// method definitions
// ===========================================================================

GNEHelpAttributesDialog::GNEHelpAttributesDialog(GNEApplicationWindow* applicationWindow, const GNEAttributeCarrier* AC) :
    GNEDialog(applicationWindow, TLF("Attributes of %", AC->getTagStr()).c_str(),
              GUIIcon::MODEINSPECT, DialogType::BASIC_HELP, GNEDialog::Buttons::OK,
              OpenType::MODAL, ResizeMode::RESIZABLE) {
    // Create FXTable
    FXTable* table = new FXTable(myContentFrame, this, MID_TABLE, GUIDesignTableNotEditable);
    // configure table
    table->setVisibleRows((FXint)(AC->getTagProperty()->getNumberOfAttributes()));
    table->setVisibleColumns(6);
    table->setTableSize((FXint)(AC->getTagProperty()->getNumberOfAttributes()), 6);
    table->setBackColor(GUIDesignBackgroundColorWhite);
    table->setColumnText(0, TL("Attribute"));
    table->setColumnText(1, TL("Category"));
    table->setColumnText(2, TL("Description"));
    table->setColumnText(3, TL("Allowed values"));
    table->setColumnText(4, TL("Default option"));
    table->setColumnText(5, TL("Definition"));
    table->getRowHeader()->setWidth(0);
    table->setColumnHeaderHeight(GUIDesignHeight);
    // Iterate over vector of additional parameters
    int itemIndex = 0;
    // add internal attributes
    addAttributes(AC, table, itemIndex, false);
    // add netedit attributes
    addAttributes(AC, table, itemIndex, true);
    table->fitRowsToContents(0, itemIndex);
    // set header
    FXHeader* header = table->getColumnHeader();
    for (int col = 0; col < table->getNumColumns(); col++) {
        header->setItemJustify(col, JUSTIFY_CENTER_X);
        table->setColumnWidth(col, MAX2(table->getMinColumnWidth(col), header->getItem(col)->getWidth(header)));
    }
    // open modal dialog
    openDialog();
}


GNEHelpAttributesDialog::~GNEHelpAttributesDialog() {
}


void
GNEHelpAttributesDialog::runInternalTest(const InternalTestStep::DialogArgument* /*dialogArgument*/) {
    // nothing to do
}


void
GNEHelpAttributesDialog::addAttributes(const GNEAttributeCarrier* AC, FXTable* table, int& itemIndex, const bool neteditAttributes) {
    for (const auto& attrProperty : AC->getTagProperty()->getAttributeProperties()) {
        if (attrProperty->isNeteditEditor() == neteditAttributes) {
            table->setItemText(itemIndex, 0, attrProperty->getAttrStr().c_str());
            table->setItemText(itemIndex, 1, attrProperty->getCategory().c_str());
            table->setItemText(itemIndex, 2, attrProperty->getDescription().c_str());
            std::string allowed;
            if (!attrProperty->getDiscreteValues().empty()) {
                allowed = joinToString(attrProperty->getDiscreteValues(), ", ");
            } else if (attrProperty->isVClass()) {
                allowed = "all, " + joinToString(getVehicleClassNamesList(SVCAll), ", ");
            } else if (attrProperty->hasAttrRange()) {
                allowed = "[" + toString(attrProperty->getMinimumRange()) + ", " + toString(attrProperty->getMaximumRange()) + "]";
            } else if (attrProperty->isProbability()) {
                allowed = "[0, 1]";
            } else if (attrProperty->isBool()) {
                allowed = "true, false";
            }
            table->setItemText(itemIndex, 3, StringUtils::wrapText(allowed, 44).c_str());
            if (!attrProperty->getDefaultOption().empty()) {
                table->setItemText(itemIndex, 4, ("--" + attrProperty->getDefaultOption()).c_str());
            }
            table->setItemText(itemIndex, 5, attrProperty->getDefinition().c_str());
            for (int col = 0; col < table->getNumColumns(); col++) {
                table->setItemJustify(itemIndex, col, col < 3 ? FXTableItem::CENTER_X : FXTableItem::LEFT);
            }
            itemIndex++;
        }
    }
}

/****************************************************************************/
