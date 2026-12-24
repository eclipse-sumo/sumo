/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026 German Aerospace Center (DLR) and others.
// This program and the accompanying materials are made available under the
// terms of the Eclipse Public License 2.0 which is available at
// https://www.eclipse.org/legal/epl-2.0/
// This Source Code may also be made available under the following Secondary
// Licenses when the conditions for such availability set forth in the Eclipse
// Public License, v. 2.0 are satisfied: GNU General Public License, version 2
// or later which is available at
// https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
// SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later
/****************************************************************************/
/// @file    GUIDialog_SimulationInputs.cpp
/// @author  Mark Colley
/// @date    December 2026
/****************************************************************************/
#include <config.h>

#include <memory>
#include <utils/common/FileHelpers.h>
#include <utils/common/StringTokenizer.h>
#include <utils/common/StringUtils.h>
#include <utils/common/SUMOXMLDefinitions.h>
#include <utils/common/ToString.h>
#include <utils/gui/div/GUIDesigns.h>
#include "GUIDialog_SimulationInputs.h"


FXDEFMAP(GUIDialog_SimulationInputs) GUIDialog_SimulationInputsMap[] = {
    FXMAPFUNC(SEL_COMMAND, GUIDialog_SimulationInputs::ID_BROWSE_ROUTES, GUIDialog_SimulationInputs::onCmdBrowse),
    FXMAPFUNC(SEL_COMMAND, GUIDialog_SimulationInputs::ID_BROWSE_ADDITIONALS, GUIDialog_SimulationInputs::onCmdBrowse),
    FXMAPFUNC(SEL_COMMAND, FXDialogBox::ID_ACCEPT, GUIDialog_SimulationInputs::onCmdLoad),
};

FXIMPLEMENT(GUIDialog_SimulationInputs, FXDialogBox, GUIDialog_SimulationInputsMap, ARRAYNUMBER(GUIDialog_SimulationInputsMap))


GUIDialog_SimulationInputs::GUIDialog_SimulationInputs(FXWindow* parent, const std::string& routeFiles,
        const std::string& additionalFiles, const FXString& folder) :
    FXDialogBox(parent, TL("Load Simulation Inputs"), DECOR_TITLE | DECOR_BORDER | DECOR_RESIZE),
    myFolder(folder) {
    auto* content = new FXVerticalFrame(this, LAYOUT_FILL_X | LAYOUT_FILL_Y);
    new FXLabel(content, TL("Separate multiple file names with commas."));
    auto* fields = new FXMatrix(content, 3, MATRIX_BY_COLUMNS | LAYOUT_FILL_X);
    new FXLabel(fields, TL("Route files"));
    myRouteFiles = new FXTextField(fields, 44, nullptr, 0, FRAME_SUNKEN | FRAME_THICK | LAYOUT_FILL_X);
    myRouteFiles->setText(routeFiles.c_str());
    GUIDesigns::buildFXButton(fields, TL("Browse &routes..."), "", "", nullptr, this, ID_BROWSE_ROUTES);
    new FXLabel(fields, TL("Additional files"));
    myAdditionalFiles = new FXTextField(fields, 44, nullptr, 0, FRAME_SUNKEN | FRAME_THICK | LAYOUT_FILL_X);
    myAdditionalFiles->setText(additionalFiles.c_str());
    GUIDesigns::buildFXButton(fields, TL("Browse &additionals..."), "", "", nullptr, this, ID_BROWSE_ADDITIONALS);
    auto* buttons = new FXHorizontalFrame(content, LAYOUT_RIGHT | PACK_UNIFORM_WIDTH);
    GUIDesigns::buildFXButton(buttons, TL("&Load"), "", "", nullptr, this, ID_ACCEPT,
                            BUTTON_DEFAULT | FRAME_RAISED | FRAME_THICK);
    GUIDesigns::buildFXButton(buttons, TL("&Cancel"), "", "", nullptr, this, ID_CANCEL,
                            BUTTON_NORMAL);
}


void
GUIDialog_SimulationInputs::create() {
    FXDialogBox::create();
    myRouteFiles->setFocus();
}


std::string
GUIDialog_SimulationInputs::getRouteFiles() const {
    return myRouteFiles->getText().text();
}


std::string
GUIDialog_SimulationInputs::getAdditionalFiles() const {
    return myAdditionalFiles->getText().text();
}


const FXString&
GUIDialog_SimulationInputs::getFolder() const {
    return myFolder;
}


long
GUIDialog_SimulationInputs::onCmdBrowse(FXObject*, FXSelector sel, void*) {
    const bool routes = FXSELID(sel) == ID_BROWSE_ROUTES;
    FXFileDialog dialog(this, routes ? TL("Open Route Files") : TL("Open Additional Files"));
    dialog.setSelectMode(SELECTFILE_MULTIPLE);
    dialog.setPatternList(routes ? SUMOXMLDefinitions::RouteFileExtensions.getMultilineString().c_str()
                          : SUMOXMLDefinitions::AdditionalFileExtensions.getMultilineString().c_str());
    if (!myFolder.empty()) {
        dialog.setDirectory(myFolder);
    }
    if (dialog.execute(PLACEMENT_OWNER)) {
        const std::unique_ptr<FXString[]> selection(dialog.getFilenames());
        if (selection != nullptr) {
            std::vector<std::string> files;
            for (int i = 0; !selection[i].empty(); ++i) {
                const std::string file = selection[i].text();
                if (file.find(',') != std::string::npos) {
                    FXMessageBox::warning(this, MBOX_OK, TL("Invalid file name"),
                                          "%s", TL("File names containing commas cannot be selected in a file list."));
                    return 1;
                }
                files.push_back(file);
            }
            myFolder = dialog.getDirectory();
            (routes ? myRouteFiles : myAdditionalFiles)->setText(joinToString(files, ",").c_str());
        }
    }
    return 1;
}


long
GUIDialog_SimulationInputs::onCmdLoad(FXObject* sender, FXSelector sel, void* ptr) {
    for (auto* field : {myRouteFiles, myAdditionalFiles}) {
        const std::string files = StringUtils::prune(field->getText().text());
        if (!files.empty()) {
            for (const auto& token : StringTokenizer(files, ",").getVector()) {
                const std::string file = StringUtils::prune(token);
                if (!FileHelpers::isReadable(file)) {
                    const auto message = TLF("Cannot read file '%'.", file);
                    FXMessageBox::warning(this, MBOX_OK, TL("Invalid input file"), "%s", message.c_str());
                    field->setFocus();
                    return 1;
                }
            }
        }
        field->setText(files.c_str());
    }
    return FXDialogBox::onCmdAccept(sender, sel, ptr);
}
