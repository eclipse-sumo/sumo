/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2012-2026 German Aerospace Center (DLR) and others.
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
/// @file    PlainXMLFormatter.cpp
/// @author  Daniel Krajzewicz
/// @author  Michael Behrisch
/// @date    2012
///
// Static storage of an output device and its base (abstract) implementation
/****************************************************************************/
#include <config.h>

#include <utils/common/ToString.h>
#include <utils/common/StringUtils.h>
#include "PlainXMLFormatter.h"


// ===========================================================================
// static member definitions
// ===========================================================================
std::function<void(std::ostream&, bool)> PlainXMLFormatter::myHeaderWriter;
std::function<void(std::ostream&)> PlainXMLFormatter::myMetadataWriter;


// ===========================================================================
// member method definitions
// ===========================================================================
PlainXMLFormatter::PlainXMLFormatter(const int defaultIndentation)
    : OutputFormatter(OutputFormatterType::XML), myDefaultIndentation(defaultIndentation), myHavePendingOpener(false) {
}


bool
PlainXMLFormatter::writeXMLHeader(std::ostream& into, const std::string& rootElement,
                                  const std::map<SumoXMLAttr, std::string>& attrs,
                                  bool includeConfig) {
    if (myXMLStack.empty()) {
        if (myHeaderWriter) {
            myHeaderWriter(into, includeConfig);
        }
        openTag(into, rootElement);
        for (std::map<SumoXMLAttr, std::string>::const_iterator it = attrs.begin(); it != attrs.end(); ++it) {
            writeAttr(into, it->first, it->second, false);
        }
        into << ">\n";
        if (myMetadataWriter) {
            myMetadataWriter(into);
        }
        myHavePendingOpener = false;
        return true;
    }
    return false;
}


void
PlainXMLFormatter::openTag(std::ostream& into, const std::string& xmlElement) {
    if (myHavePendingOpener) {
        into << ">\n";
    }
    myHavePendingOpener = true;
    const size_t indent = 4 * (myXMLStack.size() + myDefaultIndentation);
    if (into.width() == 0) {
        myTagText.assign(indent, ' ');
        myTagText += '<';
        myTagText += xmlElement;
        into << myTagText;
    } else {
        into << std::string(indent, ' ') << "<" << xmlElement;
    }
    myXMLStack.push_back(xmlElement);
}


void
PlainXMLFormatter::openTag(std::ostream& into, const SumoXMLTag& xmlElement) {
    openTag(into, toString(xmlElement));
}


bool
PlainXMLFormatter::closeTag(std::ostream& into, const std::string& comment) {
    if (!myXMLStack.empty()) {
        if (myHavePendingOpener) {
            if (comment.empty() && into.width() == 0) {
                into << "/>\n";
            } else {
                into << "/>" << comment << "\n";
            }
            myHavePendingOpener = false;
        } else {
            const size_t indent = 4 * (myXMLStack.size() + myDefaultIndentation - 1);
            if (comment.empty() && into.width() == 0) {
                myTagText.assign(indent, ' ');
                myTagText += "</";
                myTagText += myXMLStack.back();
                myTagText += ">\n";
                into << myTagText;
            } else {
                into << std::string(indent, ' ') << "</" << myXMLStack.back() << ">" << comment << "\n";
            }
        }
        myXMLStack.pop_back();
        return true;
    }
    return false;
}


void
PlainXMLFormatter::writePreformattedTag(std::ostream& into, const std::string& val) {
    if (myHavePendingOpener) {
        into << ">\n";
        myHavePendingOpener = false;
    }
    into << val;
}


void
PlainXMLFormatter::writePadding(std::ostream& into, const std::string& val) {
    into << val;
}


void
PlainXMLFormatter::writeAttr(std::ostream& into, const std::string& attr, const std::string& val, const bool escape) {
    into << " " << attr << "=\"" << (escape ? StringUtils::escapeXML(val) : val) << "\"";
}


void
PlainXMLFormatter::writeAttr(std::ostream& into, const SumoXMLAttr attr, const std::string& val, const bool escape) {
    into << " " << toString(attr) << "=\"" << (escape ? StringUtils::escapeXML(val) : val) << "\"";
}


/****************************************************************************/
