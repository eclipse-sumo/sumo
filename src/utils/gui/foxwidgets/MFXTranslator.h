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
/// @file    MFXTranslator.h
/// @author  Mark Colley
/// @date    2026-12-26
///
// Translates the strings of the FOX standard dialogs with gettext
/****************************************************************************/
#pragma once
#include <config.h>

#include <utils/foxtools/fxheader.h>
#include <FXTranslator.h>


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class MFXTranslator
 * @brief Translator for the strings which FOX passes to FXWindow::tr, e.g. the labels of the file dialog
 */
class MFXTranslator : public FXTranslator {

public:
    /// @brief Constructor
    MFXTranslator(FXApp* app);

    /// @brief returns the gettext translation of the given message
    const FXchar* tr(const FXchar* context, const FXchar* message, const FXchar* hint) const override;

private:
    /// @brief invalidated copy constructor
    MFXTranslator(const MFXTranslator&) = delete;

    /// @brief invalidated assignment operator
    MFXTranslator& operator=(const MFXTranslator&) = delete;
};
