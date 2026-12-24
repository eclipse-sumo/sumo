/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2002-2026 German Aerospace Center (DLR) and others.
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
/// @file    GenericSAXHandler.cpp
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @author  Michael Behrisch
/// @author  Laura Bieker
/// @date    Sept 2002
///
// A handler which converts occurring elements and attributes into enums
/****************************************************************************/
#include <config.h>

#include <algorithm>
#include <cassert>
#include "GenericSAXHandler.h"
#include <utils/common/StringUtils.h>
#include <utils/common/StringUtils.h>
#include <utils/common/FileHelpers.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/ToString.h>
#include "SUMOSAXAttributesImpl_Xerces.h"
#include "XMLSubSys.h"


// ===========================================================================
// class definitions
// ===========================================================================
struct GenericSAXHandler::Vocabulary {
    Vocabulary(const SequentialStringBijection::Entry* tags, int terminatorTag,
               const SequentialStringBijection::Entry* attrs, int terminatorAttr) {
        for (int i = 0; tags[i].key != terminatorTag; ++i) {
            tagIds.emplace(tags[i].str, tags[i].key);
        }
        for (int i = 0; attrs[i].key != terminatorAttr; ++i) {
            assert(attrs[i].key >= 0);
            const auto key = static_cast<std::size_t>(attrs[i].key);
            if (key >= xmlAttributeNames.size()) {
                attributeNames.resize(key + 1);
                xmlAttributeNames.resize(key + 1);
                xmlAttributeStorage.resize(key + 1);
            }
            attributeNames[key] = attrs[i].str;
            const std::string& name = attributeNames[key];
            auto converted = std::make_unique<XMLCh[]>(name.size() + 1);
            std::copy(name.begin(), name.end(), converted.get());
            xmlAttributeNames[key] = converted.get();
            xmlAttributeStorage[key] = std::move(converted);
        }
    }

    std::map<std::string, int> tagIds;
    std::vector<std::string> attributeNames;
    std::vector<XMLCh*> xmlAttributeNames;
    std::vector<std::unique_ptr<XMLCh[]>> xmlAttributeStorage;
};


std::shared_ptr<const GenericSAXHandler::Vocabulary>
GenericSAXHandler::makeVocabulary(const SequentialStringBijection::Entry* tags, int terminatorTag,
                                  const SequentialStringBijection::Entry* attrs, int terminatorAttr) {
    return std::make_shared<const Vocabulary>(tags, terminatorTag, attrs, terminatorAttr);
}


GenericSAXHandler::GenericSAXHandler(
    SequentialStringBijection::Entry* tags, int terminatorTag,
    SequentialStringBijection::Entry* attrs, int terminatorAttr,
    const std::string& file, const std::string& expectedRoot)
    : GenericSAXHandler(makeVocabulary(tags, terminatorTag, attrs, terminatorAttr), file, expectedRoot) {}


GenericSAXHandler::GenericSAXHandler(std::shared_ptr<const Vocabulary> vocabulary,
                                    const std::string& file, const std::string& expectedRoot)
    : myVocabulary(std::move(vocabulary)), myParentHandler(nullptr),
      myParentIndicator(SUMO_TAG_NOTHING), myFileName(file),
      myExpectedRoot(expectedRoot), myNextSectionStart(-1, nullptr) {}


GenericSAXHandler::~GenericSAXHandler() {
    delete myNextSectionStart.second;
}


void
GenericSAXHandler::setFileName(const std::string& name) {
    myFileName = name;
}


const std::string&
GenericSAXHandler::getFileName() const {
    return myFileName;
}


void
GenericSAXHandler::startElement(const XMLCh* const /*uri*/,
                                const XMLCh* const /*localname*/,
                                const XMLCh* const qname,
                                const XERCES_CPP_NAMESPACE::Attributes& attrs) {
    std::string name = XMLSubSys::transcode(qname);
    if (!myRootSeen && myExpectedRoot != "" && name != myExpectedRoot) {
        WRITE_WARNINGF(TL("Found root element '%' in file '%' (expected '%')."), name, getFileName(), myExpectedRoot);
    }
    myRootSeen = true;
    myCharactersVector.clear();
    const int element = convertTag(name);
    if (mySectionSeen && !mySectionOpen && element != mySection) {
        mySectionEnded = true;
        myNextSectionStart.first = element;
        myNextSectionStart.second = new SUMOSAXAttributesImpl_Xerces(attrs, myVocabulary->xmlAttributeNames, myVocabulary->attributeNames, name);
        return;
    }
    if (element == mySection) {
        mySectionSeen = true;
        mySectionOpen = true;
    }
    SUMOSAXAttributesImpl_Xerces na(attrs, myVocabulary->xmlAttributeNames, myVocabulary->attributeNames, name);
    if (element == SUMO_TAG_INCLUDE) {
        std::string file = na.getString(SUMO_ATTR_HREF);
        if (!FileHelpers::isAbsolute(file)) {
            file = FileHelpers::getConfigurationRelative(getFileName(), file);
        }
        XMLSubSys::runParser(*this, file);
    } else {
        myStartElement(element, na);
    }
}


void
GenericSAXHandler::endElement(const XMLCh* const /*uri*/,
                              const XMLCh* const /*localname*/,
                              const XMLCh* const qname) {
    std::string name = XMLSubSys::transcode(qname);
    int element = convertTag(name);
    // collect characters
    if (myCharactersVector.size() != 0) {
        int len = 0;
        for (int i = 0; i < (int)myCharactersVector.size(); ++i) {
            len += (int)myCharactersVector[i].length();
        }
        char* buf = new char[len + 1];
        int pos = 0;
        for (int i = 0; i < (int)myCharactersVector.size(); ++i) {
            memcpy((unsigned char*) buf + pos, (unsigned char*) myCharactersVector[i].c_str(),
                   sizeof(char)*myCharactersVector[i].length());
            pos += (int)myCharactersVector[i].length();
        }
        buf[pos] = 0;

        // call user handler
        try {
            myCharacters(element, buf);
        } catch (std::runtime_error&) {
            delete[] buf;
            throw;
        }
        delete[] buf;
    }
    if (element == mySection) {
        mySectionOpen = false;
    }
    if (element != SUMO_TAG_INCLUDE) {
        myEndElement(element);
        if (myParentHandler && myParentIndicator == element) {
            XMLSubSys::setHandler(*myParentHandler);
            myParentIndicator = SUMO_TAG_NOTHING;
            myParentHandler = nullptr;
        }
    }
}


void
GenericSAXHandler::registerParent(const int tag, GenericSAXHandler* handler) {
    myParentHandler = handler;
    myParentIndicator = tag;
    XMLSubSys::setHandler(*this);
}


void
GenericSAXHandler::characters(const XMLCh* const chars,
                              const XERCES3_SIZE_t length) {
    if (myCollectCharacterData) {
        myCharactersVector.push_back(XMLSubSys::transcode(chars, (int)length));
    }
}


int
GenericSAXHandler::convertTag(const std::string& tag) const {
    const auto found = myVocabulary->tagIds.find(tag);
    return found == myVocabulary->tagIds.end() ? SUMO_TAG_NOTHING : found->second;
}


std::string
GenericSAXHandler::buildErrorMessage(const XERCES_CPP_NAMESPACE::SAXParseException& exception) {
    std::ostringstream buf;
    const XMLCh* const sysId = exception.getSystemId();
    if (sysId != nullptr) {
        const std::string url = XMLSubSys::transcode(sysId);
        if (StringUtils::startsWith(url, "http:") || StringUtils::startsWith(url, "https:")) {
            buf << "Failed to read " << url << ".\n";
        }
    }
    if (XMLSubSys::transcode(exception.getMessage()).find("NetAccessor") != std::string::npos) {
        buf << "No network access.\n";
    }
    if (buf.tellp() == 0) {
        char* pMsg = XERCES_CPP_NAMESPACE::XMLString::transcode(exception.getMessage());
        buf << pMsg << "\n";
        XERCES_CPP_NAMESPACE::XMLString::release(&pMsg);
    }
    buf << TL(" In file '") << getFileName() << "'\n";
    buf << TL(" At line/column ") << exception.getLineNumber() + 1
        << '/' << exception.getColumnNumber() << ".\n";
    return buf.str();
}


void
GenericSAXHandler::warning(const XERCES_CPP_NAMESPACE::SAXParseException& exception) {
    WRITE_WARNING(buildErrorMessage(exception));
}


void
GenericSAXHandler::error(const XERCES_CPP_NAMESPACE::SAXParseException& exception) {
    throw ProcessError(buildErrorMessage(exception));
}


void
GenericSAXHandler::fatalError(const XERCES_CPP_NAMESPACE::SAXParseException& exception) {
    throw ProcessError(buildErrorMessage(exception));
}


void
GenericSAXHandler::myStartElement(int, const SUMOSAXAttributes&) {}


void
GenericSAXHandler::myCharacters(int, const std::string&) {}


void
GenericSAXHandler::myEndElement(int) {}

void
GenericSAXHandler::callParentEnd(int element) {
    if (myParentHandler) {
        myParentHandler->myEndElement(element);
    }
}

/****************************************************************************/
