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
/// @file    SystemFrame.cpp
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @author  Michael Behrisch
/// @date    Mon, 23.06.2003
///
// A set of actions common to all applications
/****************************************************************************/
#include <config.h>

#include <cstdlib>
#include <string>
#include <utils/common/FileHelpers.h>
#include <utils/common/filesystem_compat.h>
#include <utils/common/StdDefs.h>
#include <utils/common/MsgHandler.h>
#include <utils/options/OptionsCont.h>
#include <utils/options/OptionsIO.h>
#include <utils/common/StringUtils.h>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/common/RandHelper.h>
#include <utils/xml/XMLSubSys.h>
#include "SystemFrame.h"
#ifdef PROJ_API_FILE
#include PROJ_API_FILE
#endif


// ===========================================================================
// method definitions
// ===========================================================================
void
SystemFrame::addConfigurationOptions(OptionsCont& oc) {
    oc.addOptionSubTopic("Configuration");

    oc.doRegister("configuration-file", 'c', new Option_FileName());
    oc.addSynonyme("configuration-file", "configuration");
    oc.addDescription("configuration-file", "Configuration", TL("Loads the named config on startup"));
    oc.addXMLDefault("configuration-file");

    oc.doRegister("save-configuration", 'C', new Option_FileName());
    oc.addSynonyme("save-config", "save-configuration");
    oc.addDescription("save-configuration", "Configuration", TL("Saves current configuration into FILE"));

    oc.doRegister("save-configuration.relative", new Option_Bool(false));
    oc.addSynonyme("save-config.relative", "save-configuration.relative");
    oc.addDescription("save-configuration.relative", "Configuration", TL("Enforce relative paths when saving the configuration"));

    oc.doRegister("save-template", new Option_FileName());
    oc.addDescription("save-template", "Configuration", TL("Saves a configuration template (empty) into FILE"));

    oc.doRegister("save-schema", new Option_FileName());
    oc.addDescription("save-schema", "Configuration", TL("Saves the configuration schema into FILE"));

    oc.doRegister("save-commented", new Option_Bool(false));
    oc.addSynonyme("save-commented", "save-template.commented");
    oc.addDescription("save-commented", "Configuration", TL("Adds comments to saved template, configuration, or schema"));
}


void
SystemFrame::addReportOptions(OptionsCont& oc) {
    oc.addOptionSubTopic("Report");

    oc.doRegister("verbose", 'v', new Option_Bool(false));
    oc.addDescription("verbose", "Report", TL("Switches to verbose output"));

    oc.doRegister("print-options", new Option_Bool(false));
    oc.addDescription("print-options", "Report", TL("Prints option values before processing"));

    oc.doRegister("help", '?', new Option_BoolExtended(false));
    oc.addDescription("help", "Report", TL("Prints this screen or selected topics"));

    oc.doRegister("version", 'V', new Option_Bool(false));
    oc.addDescription("version", "Report", TL("Prints the current version"));

    oc.doRegister("xml-validation", 'X', new Option_String("local"));
    oc.addDescription("xml-validation", "Report", "Set schema validation scheme of XML inputs (\"never\", \"local\", \"auto\" or \"always\")");

    if (oc.exists("net-file")) {
        oc.doRegister("xml-validation.net", new Option_String("never"));
        oc.addDescription("xml-validation.net", "Report", "Set schema validation scheme of SUMO network inputs (\"never\", \"local\", \"auto\" or \"always\")");
    }

    if (oc.exists("route-files")) {
        oc.doRegister("xml-validation.routes", new Option_String("local"));
        oc.addDescription("xml-validation.routes", "Report", "Set schema validation scheme of SUMO route inputs (\"never\", \"local\", \"auto\" or \"always\")");
    }

    oc.doRegister("no-warnings", 'W', new Option_Bool(false));
    oc.addSynonyme("no-warnings", "suppress-warnings", true);
    oc.addDescription("no-warnings", "Report", TL("Disables output of warnings"));

    oc.doRegister("aggregate-warnings", new Option_Integer(-1));
    oc.addDescription("aggregate-warnings", "Report", TL("Aggregate warnings of the same type whenever more than INT occur"));

#ifdef FILESYSTEM_NAMESPACE
    oc.doRegister("create-folders", new Option_Bool(false));
    oc.addDescription("create-folders", "Report", TL("Create missing output directories"));
#endif

    oc.doRegister("log", 'l', new Option_FileName());
    oc.addSynonyme("log", "log-file");
    oc.addDescription("log", "Report", TL("Writes all messages to FILE (implies verbose)"));

    oc.doRegister("message-log", new Option_FileName());
    oc.addDescription("message-log", "Report", TL("Writes all non-error messages to FILE (implies verbose)"));

    oc.doRegister("error-log", new Option_FileName());
    oc.addDescription("error-log", "Report", TL("Writes all warnings and errors to FILE"));

    oc.doRegister("log.timestamps", new Option_Bool(false));
    oc.addDescription("log.timestamps", "Report", TL("Writes timestamps in front of all messages"));

    oc.doRegister("log.processid", new Option_Bool(false));
    oc.addDescription("log.processid", "Report", TL("Writes process ID in front of all messages"));

    oc.doRegister("language", new Option_String(gLanguage));
    oc.addDescription("language", "Report", TL("Language to use in messages"));

    oc.doRegister("write-license", new Option_Bool(false));
    oc.addDescription("write-license", "Output", TL("Include license info into every output file"));

    oc.doRegister("write-metadata", new Option_Bool(false));
    oc.addDescription("write-metadata", "Output", TL("Write parsable metadata (configuration etc.) instead of comments"));

    oc.doRegister("output-prefix", new Option_String());
    oc.addDescription("output-prefix", "Output", TL("Prefix which is applied to all output files. The special string 'TIME' is replaced by the current time."));

    oc.doRegister("output-suffix", new Option_String());
    oc.addDescription("output-suffix", "Output", TL("Suffix which is applied to all output files. The special string 'TIME' is replaced by the current time."));

    oc.doRegister("precision", new Option_Integer(2));
    oc.addDescription("precision", "Output", TL("Defines the number of digits after the comma for floating point output"));

    oc.doRegister("precision.geo", new Option_Integer(6));
    oc.addDescription("precision.geo", "Output", TL("Defines the number of digits after the comma for lon,lat output"));

    oc.doRegister("output.compression", new Option_String());
    oc.addDescription("output.compression", "Output", TL("Defines the standard compression algorithm (currently only for parquet output)"));

    oc.doRegister("output.format", new Option_String("xml"));
    oc.addDescription("output.format", "Output", TL("Defines the standard output format if not derivable from the file name ('xml', 'csv', 'parquet')"));

    oc.doRegister("output.column-header", new Option_String("auto"));
    oc.addDescription("output.column-header", "Output", TL("How to derive column headers from attribute names ('none', 'tag', 'auto', 'plain', 'full')"));

    oc.doRegister("output.column-separator", new Option_String(";"));
    oc.addDescription("output.column-separator", "Output", TL("Separator in CSV output"));

    oc.doRegister("human-readable-time", 'H', new Option_Bool(false));
    oc.addDescription("human-readable-time", "Output", TL("Write time values as hour:minute:second or day:hour:minute:second rather than seconds"));
}


bool
SystemFrame::checkOptions(OptionsCont& oc) {
#if defined(PROJ_VERSION_MAJOR) && PROJ_VERSION_MAJOR >= 6
    const std::string executable = OptionsIO::getExecutablePath();
    const char* projData = std::getenv("PROJ_DATA");
    const char* projLib = std::getenv("PROJ_LIB");
    if (!executable.empty() && (projData == nullptr || *projData == '\0') && (projLib == nullptr || *projLib == '\0')) {
        const std::string binDir = FileHelpers::getFilePath(executable);
        std::string projDir = binDir.empty() ? "" : binDir + "../data/proj";
        if (projDir.empty() || !FileHelpers::isReadable(projDir + "/proj.db")) {
            const char* sumoHome = std::getenv("SUMO_HOME");
            projDir = sumoHome == nullptr || *sumoHome == '\0' ? "" : std::string(sumoHome) + "/data/proj";
        }
        if (!projDir.empty() && FileHelpers::isReadable(projDir + "/proj.db")) {
            const char* paths[] = {projDir.c_str()};
            proj_context_set_search_paths(PJ_DEFAULT_CTX, 1, paths);
        }
    }
#endif
    gPrecision = oc.getInt("precision");
    if (oc.exists("emission-output.precision")) {
        gPrecisionEmissions = oc.getInt("emission-output.precision");
    }
    gPrecisionGeo = oc.getInt("precision.geo");
    gHumanReadableTime = oc.getBool("human-readable-time");
    if (oc.exists("weights.random-factor")) {
        gWeightsRandomFactor = oc.getFloat("weights.random-factor");
    }
    if (oc.exists("persontrip.walk-opposite-factor")) {
        gWeightsWalkOppositeFactor = oc.getFloat("persontrip.walk-opposite-factor");
    }
    if (oc.exists("xml-validation.routes") && oc.isDefault("xml-validation.routes") && !oc.isDefault("xml-validation")) {
        oc.setDefault("xml-validation.routes", oc.getString("xml-validation"));
    }
    if ((oc.exists("ignore-errors") && oc.getBool("ignore-errors")) || gSimulation) {
        gIgnoreUnknownVClass = true;
    }
    std::cout << std::setprecision(gPrecision);
    return true;
}


void
SystemFrame::updateOutputSettings(const OptionsCont& oc) {
    OutputDevice::Settings& settings = OutputDevice::mySettings;
    settings.format = oc.exists("output.format") ? oc.getString("output.format") : "";
    settings.prefix = oc.exists("output-prefix") && oc.isSet("output-prefix") ? oc.getString("output-prefix") : "";
    settings.suffix = oc.exists("output-suffix") && oc.isSet("output-suffix") ? oc.getString("output-suffix") : "";
    if (oc.exists("output.column-header")) {
        settings.columnHeader = oc.getString("output.column-header");
    }
    if (oc.exists("output.column-separator")) {
        settings.columnSeparator = oc.getString("output.column-separator");
    }
    settings.compression = oc.exists("output.compression") ? oc.getString("output.compression") : "";
    settings.loadTime = OptionsIO::getLoadTime();
    settings.createFolders = oc.exists("create-folders") && oc.getBool("create-folders");
    std::function<void(std::ostream&)> metadataWriter;
    if (oc.exists("write-metadata") && oc.getBool("write-metadata")) {
        metadataWriter = [](std::ostream & into) {
            const OptionsCont& oc = OptionsCont::getOptions();
            into << "    <metadata created_at=\"" << StringUtils::isoTimeString() << "\" created_by=\"" << oc.getFullName() << "\">\n";
            oc.writeConfiguration(into, true, false, false, "", false, true, "        ");
            into << "    </metadata>\n";
        };
    }
    PlainXMLFormatter::setHeaderWriters([](std::ostream & into, bool includeConfig) {
        OptionsCont::getOptions().writeXMLHeader(into, includeConfig);
    }, metadataWriter);
}


void
SystemFrame::initOutputOptions() {
    updateOutputSettings(OptionsCont::getOptions());
    // initialize console properly
    OutputDevice::getDevice("stdout");
    OutputDevice::getDevice("stderr");
    OptionsCont& oc = OptionsCont::getOptions();
    MsgHandler::getWarningInstance()->setAggregationThreshold(oc.getInt("aggregate-warnings"));
    MsgHandler::getErrorInstance()->setAggregationThreshold(oc.getInt("aggregate-warnings"));
    if (oc.getBool("no-warnings")) {
        MsgHandler::getWarningInstance()->removeRetriever(&OutputDevice::getDevice("stderr"));
    }
    // build the logger if possible
    if (oc.isSet("log", false)) {
        OutputDevice* logFile = &OutputDevice::getDevice(oc.getString("log"));
        MsgHandler::getErrorInstance()->addRetriever(logFile);
        if (!oc.getBool("no-warnings")) {
            MsgHandler::getWarningInstance()->addRetriever(logFile);
        }
        MsgHandler::getMessageInstance()->addRetriever(logFile);
        if (oc.getBool("log.timestamps")) {
            MsgHandler::setWriteTimestamps(true);
        }
        if (oc.getBool("log.processid")) {
            MsgHandler::setWriteProcessId(true);
        }
    }
    if (oc.isSet("message-log", false)) {
        OutputDevice* logFile = &OutputDevice::getDevice(oc.getString("message-log"));
        MsgHandler::getMessageInstance()->addRetriever(logFile);
    }
    if (oc.isSet("error-log", false)) {
        OutputDevice* logFile = &OutputDevice::getDevice(oc.getString("error-log"));
        MsgHandler::getErrorInstance()->addRetriever(logFile);
        MsgHandler::getWarningInstance()->addRetriever(logFile);
    }
    if (oc.getBool("verbose")) {
        MsgHandler::getErrorInstance()->addInitialMessage("Repeating initial error messages:");
    } else {
        MsgHandler::getMessageInstance()->removeRetriever(&OutputDevice::getDevice("stdout"));
    }
}


void
SystemFrame::close() {
    // flush aggregated warnings
    MsgHandler::getWarningInstance()->clear();
    // close all output devices
    OutputDevice::closeAll();
    // close the xml-subsystem
    XMLSubSys::close();
    // delete build program options
    OptionsCont::getOptions().clear();
    // delete messages
    MsgHandler::cleanupOnEnd();
}


void
SystemFrame::insertRandOptions(OptionsCont& oc) {
    // registers random number options
    oc.addOptionSubTopic("Random Number");

    oc.doRegister("random", new Option_Bool(false));
    oc.addSynonyme("random", "abs-rand", true);
    oc.addDescription("random", "Random Number", TL("Initialises the random number generator with the current system time"));

    oc.doRegister("seed", new Option_Integer(23423));
    oc.addSynonyme("seed", "srand", true);
    oc.addDescription("seed", "Random Number", TL("Initialises the random number generator with the given value"));
}


void
SystemFrame::initRandGlobal(SumoRNG* which) {
    OptionsCont& oc = OptionsCont::getOptions();
    RandHelper::initRand(which, oc.getBool("random"), oc.getInt("seed"));
}


/****************************************************************************/
