/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2006-2026 German Aerospace Center (DLR) and others.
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
/// @file    MFXTranslator.cpp
/// @author  Mark Colley
/// @date    2026-12-26
///
// Translates the strings of the FOX standard dialogs with gettext
/****************************************************************************/
#include <config.h>

#include <utils/common/Translation.h>

#include "MFXTranslator.h"


// ===========================================================================
// strings of the FOX 1.6 dialogs
// ===========================================================================
// FOX calls tr() with these literals. They are listed here only so that xgettext
// (tools/build_config/i18n.py) adds them to the catalogues.
#if 0
// FXFileSelector
TL("Name");
TL("Type");
TL("Size");
TL("Modified Date");
TL("User");
TL("Group");
TL("Attributes");
TL("Link");
TL("Create new directory with name: ");
TL("Create New Directory");
TL("File or directory %s already exists.\n");
TL("Already Exists");
TL("Cannot create directory %s.\n");
TL("Cannot Create");
TL("&File Name:");
TL("&OK");
TL("File F&ilter:");
TL("Read Only");
TL("&Cancel");
TL("Directory:");
TL("&Set bookmark\t\tBookmark current directory.");
TL("&Clear bookmarks\t\tClear bookmarks.");
TL("\tGo up one directory\tMove up to higher directory.");
TL("\tGo to home directory\tBack to home directory.");
TL("\tGo to work directory\tBack to working directory.");
TL("\tBookmarks\tVisit bookmarked directories.");
TL("\tCreate new directory\tCreate new directory.");
TL("\tShow list\tDisplay directory with small icons.");
TL("\tShow icons\tDisplay directory with big icons.");
TL("\tShow details\tDisplay detailed directory listing.");
TL("\tHide Hidden Files\tHide hidden files and directories.");
TL("\tShow hidden files\tShow hidden files and directories.");
TL("Copy file from location:\n\n%s\n\nto location: ");
TL("Copy File");
TL("Unable to copy file:\n\n%s  to:  %s\n\nContinue with operation?");
TL("Error Copying File");
TL("Unable to delete file:\n\n%s\n\nContinue with operation?");
TL("Error Deleting File");
TL("Deleting files");
TL("Move file from location:\n\n%s\n\nto location: ");
TL("Move File");
TL("Unable to move file:\n\n%s  to:  %s\n\nContinue with operation?");
TL("Error Moving File");
TL("Link file from location:\n\n%s\n\nto location: ");
TL("Link File");
TL("Unable to link file:\n\n%s  to:  %s\n\nContinue with operation?");
TL("Error Linking File");
TL("Up one level");
TL("Home directory");
TL("Work directory");
TL("Select all");
TL("Sort by");
TL("Time");
TL("Reverse");
TL("Ignore case");
TL("View");
TL("Small icons");
TL("Big icons");
TL("Details");
TL("Rows");
TL("Columns");
TL("Hidden files");
TL("Preview images");
TL("Normal images");
TL("Medium images");
TL("Giant images");
TL("Bookmarks");
TL("Set bookmark");
TL("Clear bookmarks");
TL("New directory...");
TL("Copy...");
TL("Move...");
TL("Link...");
TL("Delete...");
TL("Are you sure you want to delete the file:\n\n%s");
// FXDirSelector
TL("Deleting file");
TL("&Directory:");
TL("Sorting");
// FXMessageBox
TL("&Yes");
TL("&No");
TL("&Quit");
TL("&Save");
TL("&Skip");
TL("Skip &All");
TL("&Don't Save");
// FXColorSelector
TL("&Accept");
TL("\tPick color");
TL("\tRed, Green, Blue");
TL("\tHue, Saturation, Value");
TL("&Red:");
TL("&Green:");
TL("&Blue:");
TL("&Alpha:");
TL("Alpha:");
TL("Hue:");
TL("Saturation:");
TL("Value:");
TL("\tCyan, Magenta, Yellow");
TL("Cyan:");
TL("Magenta:");
TL("Yellow:");
TL("\tBy Name");
// FXReplaceDialog
TL("&Replace");
TL("Re&place All");
TL("S&earch for:");
TL("Replace &with:");
TL("Ex&act");
TL("&Ignore Case");
TL("E&xpression");
TL("&Backward");
#endif


// ===========================================================================
// method definitions
// ===========================================================================
MFXTranslator::MFXTranslator(FXApp* app) :
    FXTranslator(app) {
}


const FXchar*
MFXTranslator::tr(const FXchar* /* context */, const FXchar* message, const FXchar* /* hint */) const {
    // gettext("") returns the header of the catalogue
    if (message == nullptr || message[0] == '\0') {
        return message;
    }
    return TL(message);
}


/****************************************************************************/
