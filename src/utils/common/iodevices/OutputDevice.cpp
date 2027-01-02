/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2004-2026 German Aerospace Center (DLR) and others.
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
/// @file    OutputDevice.cpp
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @author  Michael Behrisch
/// @date    2004
///
// Static storage of an output device and its base (abstract) implementation
/****************************************************************************/
#include <config.h>

#include <map>
#include <fstream>
#include <sstream>
#include <string>
#include <iomanip>
#ifdef WIN32
#include <windows.h>
#endif
#include "OutputDevice.h"
#include "OutputDevice_File.h"
#include "OutputDevice_COUT.h"
#include "OutputDevice_CERR.h"
#include "OutputDevice_Network.h"
#include "PlainXMLFormatter.h"
#include <utils/common/StringTokenizer.h>
#include <utils/common/StringUtils.h>
#include <utils/common/UtilExceptions.h>
#include <utils/common/FileHelpers.h>
#include <utils/common/ToString.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/Parameterised.h>


// ===========================================================================
// static member definitions
// ===========================================================================
OutputDevice::Settings OutputDevice::mySettings;
std::map<std::string, OutputDevice*> OutputDevice::myOutputDevices;
int OutputDevice::myPrevConsoleCP = -1;


namespace {
std::string
expandTimeAndEnv(std::string value, const std::chrono::time_point<std::chrono::system_clock>& loadTime) {
    const std::string::size_type metaTimeIndex = value.find("TIME");
    if (metaTimeIndex != std::string::npos) {
        const time_t rawtime = std::chrono::system_clock::to_time_t(loadTime);
        char buffer[80];
        struct tm* timeinfo = localtime(&rawtime);
        strftime(buffer, 80, "%Y-%m-%d-%H-%M-%S", timeinfo);
        value.replace(metaTimeIndex, 4, buffer);
    }
    return StringUtils::substituteEnvironment(value, &loadTime);
}


bool
hasParentTraversal(const std::string& path) {
    for (const std::string& part : StringTokenizer(path, "\\/", true).getVector()) {
        if (part == "..") {
            return true;
        }
    }
    return false;
}
}


// ===========================================================================
// static method definitions
// ===========================================================================
std::string
OutputDevice::relocateOutput(const std::string& filename, const std::string& basePath) {
    const std::string relocated = FileHelpers::checkForRelativity(filename, basePath);
    const std::string baseDir = FileHelpers::getFilePath(basePath);
    if (!baseDir.empty() && relocated == baseDir + filename) {
        mySettings.relocatedOutputs[relocated] = std::make_pair(filename, baseDir);
    }
    return relocated;
}


void
OutputDevice::registerRelocation(const std::string& relocated, const std::string& baseDir) {
    if (baseDir.empty()) {
        return;
    }
    std::string decodedBaseDir = baseDir;
    try {
        decodedBaseDir = StringUtils::urlDecode(baseDir);
    } catch (NumberFormatException&) {
        decodedBaseDir = baseDir;
    }
    if (StringUtils::startsWith(relocated, decodedBaseDir)) {
        mySettings.relocatedOutputs[relocated] = std::make_pair(relocated.substr(decodedBaseDir.size()), decodedBaseDir);
    } else if (StringUtils::startsWith(relocated, baseDir)) {
        mySettings.relocatedOutputs[relocated] = std::make_pair(relocated.substr(baseDir.size()), baseDir);
    }
}


void
OutputDevice::inheritRelocation(const std::string& sourcePath, const std::string& derivedPath) {
    const auto it = mySettings.relocatedOutputs.find(sourcePath);
    if (it != mySettings.relocatedOutputs.end() && StringUtils::startsWith(derivedPath, it->second.second)) {
        mySettings.relocatedOutputs[derivedPath] = std::make_pair(derivedPath.substr(it->second.second.size()), it->second.second);
    }
}


OutputDevice&
OutputDevice::getDevice(const std::string& name, bool usePrefix) {
#ifdef WIN32
    // fix the windows console output on first call
    if (myPrevConsoleCP == -1) {
        myPrevConsoleCP = GetConsoleOutputCP();
        SetConsoleOutputCP(CP_UTF8);
    }
#endif
    // check whether the device has already been aqcuired
    if (myOutputDevices.find(name) != myOutputDevices.end()) {
        return *myOutputDevices[name];
    }
    // build the device
    const int len = (int)name.length();
    bool isCSV = mySettings.format == "csv" || (len > 4 && name.substr(len - 4) == ".csv") || (len > 7 && name.substr(len - 7) == ".csv.gz");
    bool isParquet = mySettings.format == "parquet" || (len > 8 && name.substr(len - 8) == ".parquet");
#ifndef HAVE_PARQUET
    if (isParquet) {
        WRITE_WARNING("Compiled without Parquet support, falling back to XML.")
        isParquet = false;
    }
#endif
    OutputDevice* dev = nullptr;
    // check whether the device shall print to stdout
    if (name == "stdout") {
        dev = OutputDevice_COUT::getDevice();
        isCSV = isParquet = false;
    } else if (name == "stderr") {
        dev = OutputDevice_CERR::getDevice();
        isCSV = isParquet = false;
    } else if (FileHelpers::isSocket(name)) {
        try {
            const bool ipv6 = name[0] == '[';  // IPv6 addresses may be written like '[::1]:8000'
            const size_t sepIndex = name.find(":", ipv6 ? name.find("]") : 0);
            const int port = StringUtils::toInt(name.substr(sepIndex + 1));
            dev = new OutputDevice_Network(ipv6 ? name.substr(1, sepIndex - 2) : name.substr(0, sepIndex), port);
        } catch (NumberFormatException&) {
            throw IOError("Given port number '" + name.substr(name.find(":") + 1) + "' is not numeric.");
        } catch (EmptyData&) {
            throw IOError(TL("No port number given."));
        }
    } else {
        std::string name2 = (name == "nul" || name == "NUL") ? "/dev/null" : name;
        std::string baseDir;
        if (usePrefix && !mySettings.prefix.empty() && name2 != "/dev/null") {
            const auto it = mySettings.relocatedOutputs.find(name2);
            if (it != mySettings.relocatedOutputs.end()) {
                name2 = it->second.first;
                baseDir = it->second.second;
            } else {
                for (const auto& entry : mySettings.relocatedPrefixes) {
                    if (StringUtils::startsWith(name2, entry.first) && StringUtils::startsWith(name2, entry.second.second)) {
                        baseDir = entry.second.second;
                        name2 = name2.substr(baseDir.size());
                        break;
                    }
                }
            }
            const std::string prefix = expandTimeAndEnv(mySettings.prefix, mySettings.loadTime);
            if (FileHelpers::isAbsolute(prefix)) {
                const bool prefixIsDir = !prefix.empty() && (prefix.back() == '/' || prefix.back() == '\\');
                if (prefixIsDir && !FileHelpers::isAbsolute(name2) && !hasParentTraversal(name2)) {
                    name2 = prefix + name2;
                } else {
                    name2 = FileHelpers::prependToLastPathComponent(prefix, name2);
                }
            } else {
                name2 = FileHelpers::prependToLastPathComponent(prefix, name2);
            }
        }
        if (usePrefix && !mySettings.suffix.empty() && name2 != "/dev/null") {
            const std::string suffix = expandTimeAndEnv(mySettings.suffix, mySettings.loadTime);
            name2 = FileHelpers::appendBeforeExtension(name2, suffix);
        }
        name2 = StringUtils::substituteEnvironment(name2, &mySettings.loadTime);
        if (!baseDir.empty()) {
            name2 = FileHelpers::checkForRelativity(name2, baseDir);
        }
        dev = new OutputDevice_File(name2, isParquet);
    }
    if (isCSV) {
        dev->setFormatter(new CSVFormatter(mySettings.columnHeader, mySettings.columnSeparator.empty() ? ';' : mySettings.columnSeparator[0]));
    }
#ifdef HAVE_PARQUET
    if (isParquet) {
        dev->setFormatter(new ParquetFormatter(mySettings.columnHeader, mySettings.compression));
    }
#endif
    dev->setPrecision();
    dev->getOStream() << std::setiosflags(std::ios::fixed);
    myOutputDevices[name] = dev;
    return *dev;
}


void
OutputDevice::flushAll() {
    for (auto item : myOutputDevices) {
        item.second->flush();
    }
}


void
OutputDevice::closeAll(bool keepErrorRetrievers) {
    std::vector<OutputDevice*> errorDevices;
    std::vector<OutputDevice*> nonErrorDevices;
    for (std::map<std::string, OutputDevice*>::iterator i = myOutputDevices.begin(); i != myOutputDevices.end(); ++i) {
        if (MsgHandler::getErrorInstance()->isRetriever(i->second)) {
            errorDevices.push_back(i->second);
        } else {
            nonErrorDevices.push_back(i->second);
        }
    }
    for (OutputDevice* const dev : nonErrorDevices) {
        try {
            dev->close();
        } catch (const IOError& e) {
            WRITE_ERROR(TL("Error on closing output devices."));
            WRITE_ERROR(e.what());
        }
    }
    if (!keepErrorRetrievers) {
        for (OutputDevice* const dev : errorDevices) {
            try {
                dev->close();
            } catch (const IOError& e) {
                std::cerr << "Error on closing error output devices." << std::endl;
                std::cerr << e.what() << std::endl;
            }
        }
#ifdef WIN32
        if (myPrevConsoleCP != -1) {
            SetConsoleOutputCP(myPrevConsoleCP);
        }
#endif
        mySettings.relocatedOutputs.clear();
        mySettings.relocatedPrefixes.clear();
    }
}


// ===========================================================================
// member method definitions
// ===========================================================================
OutputDevice::OutputDevice(const int defaultIndentation, const std::string& filename) :
    myFilename(filename), myFormatter(new PlainXMLFormatter(defaultIndentation)) {
}


OutputDevice::~OutputDevice() {
    delete myFormatter;
}


bool
OutputDevice::ok() {
    return getOStream().good();
}


const std::string&
OutputDevice::getFilename() {
    return myFilename;
}

void
OutputDevice::close() {
    while (closeTag()) {}
    for (std::map<std::string, OutputDevice*>::iterator i = myOutputDevices.begin(); i != myOutputDevices.end(); ++i) {
        if (i->second == this) {
            myOutputDevices.erase(i);
            break;
        }
    }
    MsgHandler::removeRetrieverFromAllInstances(this);
    delete this;
}


void
OutputDevice::setPrecision(int precision) {
    getOStream() << std::setprecision(precision);
}


bool
OutputDevice::writeXMLHeader(const std::string& rootElement,
                             const std::string& schemaFile,
                             std::map<SumoXMLAttr, std::string> attrs,
                             bool includeConfig) {
    if (schemaFile != "") {
        attrs[SUMO_ATTR_XMLNS] = "http://www.w3.org/2001/XMLSchema-instance";
        attrs[SUMO_ATTR_SCHEMA_LOCATION] = "http://sumo.dlr.de/xsd/" + schemaFile; // NOSONAR S5332 Xerces-C cannot handle https in schemata properly
    }
    return myFormatter->writeXMLHeader(getOStream(), rootElement, attrs, includeConfig);
}


OutputDevice&
OutputDevice::openTag(const std::string& xmlElement) {
    myFormatter->openTag(getOStream(), xmlElement);
    return *this;
}


OutputDevice&
OutputDevice::openTag(const SumoXMLTag& xmlElement) {
    myFormatter->openTag(getOStream(), xmlElement);
    return *this;
}


bool
OutputDevice::closeTag(const std::string& comment) {
    if (myFormatter->closeTag(getOStream(), comment)) {
        postWriteHook();
        return true;
    }
    return false;
}


void
OutputDevice::postWriteHook() {}


void
OutputDevice::inform(const std::string& msg, const bool progress) {
    if (progress) {
        getOStream() << msg;
    } else {
        getOStream() << msg << '\n';
    }
    postWriteHook();
}


/****************************************************************************/
