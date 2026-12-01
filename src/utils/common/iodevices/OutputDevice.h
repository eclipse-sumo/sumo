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
/// @file    OutputDevice.h
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @author  Michael Behrisch
/// @author  Mario Krumnow
/// @date    2004
///
// Static storage of an output device and its base (abstract) implementation
/****************************************************************************/
#pragma once
#include <config.h>

#include <string>
#include <map>
#include <chrono>
#include <cassert>
#include <utils/common/ToString.h>
#include <utils/xml/SUMOXMLDefinitions.h>
#include "CSVFormatter.h"
#ifdef HAVE_PARQUET
#include "ParquetFormatter.h"
#endif
#include "PlainXMLFormatter.h"

// ===========================================================================
// class declarations
// ===========================================================================
// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class OutputDevice
 * @brief Static storage of an output device and its base (abstract) implementation
 *
 * OutputDevices are basically a capsule around an std::ostream, which give a
 *  unified access to sockets, files and stdout.
 *
 * Usually, an application builds as many output devices as needed. Each
 *  output device may also be used to save outputs from several sources
 *  (several detectors, for example). Building is done using OutputDevice::getDevice()
 *  what also parses the given output description in order to decide
 *  what kind of an OutputDevice shall be built. OutputDevices are
 *  closed via OutputDevice::closeAll(), normally called at the application's
 *  end.
 *
 * Although everything that can be written to a stream can also be written
 *  to an OutputDevice, there is special support for XML tags (remembering
 *  all open tags to close them at the end). OutputDevices are still lacking
 *  support for function pointers with the '<<' operator (no endl, use '\n').
 *  The most important method to implement in subclasses is getOStream,
 *  the most used part of the interface is the '<<' operator.
 *
 * The Boolean markers are used rarely and might get removed in future versions.
 */
class OutputDevice {
public:
    /// @brief values of the output related options, handed over by SystemFrame so that this class does not depend on the options subsystem
    struct Settings {
        /// @brief the default output format ("xml", "csv" or "parquet")
        std::string format;
        /// @brief the prefix to prepend to all output file names
        std::string prefix;
        /// @brief the suffix to append to all output file names
        std::string suffix;
        /// @brief how to derive column headers (CSV and Parquet)
        std::string columnHeader = "auto";
        /// @brief the separator for CSV output
        std::string columnSeparator = ";";
        /// @brief the compression algorithm for Parquet output
        std::string compression;
        /// @brief the time the configuration was loaded, used to replace TIME in prefix, suffix and file names
        std::chrono::time_point<std::chrono::system_clock> loadTime;
    };

    /// @brief the output related option values, set by SystemFrame so that this class does not depend on the options subsystem
    static Settings mySettings;

    /// @name static access methods to OutputDevices
    /// @{

    /** @brief Returns the described OutputDevice
     *
     * Creates and returns the named device. "stdout" and "stderr" refer to the relevant console streams,
     * "hostname:port" initiates socket connection. Otherwise a filename
     * is assumed (where "nul" and "/dev/null" do what you would expect on both platforms).
     * If there already is a device with the same name this one is returned.
     *
     * @param[in] name The description of the output name/port/whatever
     * @return The corresponding (built or existing) device
     * @exception IOError If the output could not be built for any reason (error message is supplied)
     */
    static OutputDevice& getDevice(const std::string& name, bool usePrefix = true);


    /** @brief Creates the device using the output definition stored in the named option
     *
     * Creates and returns the device named by the option. Asks whether the option
     *  and retrieves the name from the option if so. Optionally the XML header
     *  gets written as well. Returns whether a device was created (option was set).
     *
     * Please note, that we do not have to consider the "application base" herein,
     *  because this call is only used to get file names of files referenced
     *  within XML-declarations of structures which paths already is aware of the
     *  cwd.
     *
     * @param[in] optionName   The name of the option to use for retrieving the output definition
     * @param[in] rootElement  The root element to use (XML-output)
     * @param[in] schemaFile   The basename of the schema file to use (XML-output)
     * @param[in] maximumDepth The expected maximum nested depth (Parquet output)
     * @return Whether a device was built (the option was set)
     * @exception IOError If the output could not be built for any reason (error message is supplied)
     */
    static bool createDeviceByOption(const std::string& optionName,
                                     const std::string& rootElement = "",
                                     const std::string& schemaFile = "",
                                     const int maximumDepth = 2);


    /** @brief Returns the device described by the option
     *
     * Returns the device named by the option. If the option is unknown, unset
     * or the device was not created before, InvalidArgument is thrown.
     *
     * Please note, that we do not have to consider the "application base" herein.
     *
     * @param[in] name The name of the option to use for retrieving the output definition
     * @return The corresponding (built or existing) device
     * @exception IOError If the output could not be built for any reason (error message is supplied)
     * @exception InvalidArgument If the option with the given name does not exist
     */
    static OutputDevice& getDeviceByOption(const std::string& name);

    /// @brief Returns whether a device with the given name has already been created
    static bool deviceExists(const std::string& name) {
        return myOutputDevices.find(name) != myOutputDevices.end();
    }

    /**  Flushes all registered devices
     */
    static void flushAll();

    /**  Closes all registered devices
     */
    static void closeAll(bool keepErrorRetrievers = false);
    /// @}

public:
    /// @name OutputDevice member methods
    /// @{

    /// @brief Constructor
    OutputDevice(const int defaultIndentation = 0, const std::string& filename = "");


    /// @brief Destructor
    virtual ~OutputDevice();


    /** @brief returns the information whether one can write into the device
     * @return Whether the device can be used (stream is good)
     */
    virtual bool ok();

    /** @brief returns the information whether the device will discard all output
     * @return Whether the device redirects to /dev/null
     */
    virtual bool isNull() {
        return false;
    }

    /// @brief get filename or suitable description of this device
    const std::string& getFilename();

    /** @brief Closes the device and removes it from the dictionary
     */
    void close();

    bool isXML() const {
        return myFormatter->getType() == OutputFormatterType::XML;
    }

    void setFormatter(OutputFormatter* formatter) {
        delete myFormatter;
        myFormatter = formatter;
    }

    /** @brief Sets the precision or resets it to default
     * @param[in] precision The accuracy (number of digits behind '.') to set
     */
    void setPrecision(int precision = gPrecision);

    /** @brief Returns the precision of the underlying stream
     */
    int getPrecision() {
        return (int)getOStream().precision();
    }

    /** @brief Writes an XML header with optional configuration
     *
     * If something has been written (myXMLStack is not empty), nothing
     *  is written and false returned.
     *
     * @param[in] rootElement The root element to use
     * @param[in] schemaFile  The basename of the schema file to use
     * @param[in] attrs Additional attributes to save within the rootElement
     * @return Whether the header could be written (stack was empty)
     * @todo Describe what is saved
     */
    bool writeXMLHeader(const std::string& rootElement,
                        const std::string& schemaFile,
                        std::map<SumoXMLAttr, std::string> attrs = std::map<SumoXMLAttr, std::string>(),
                        bool includeConfig = true);

    /** @brief Opens an XML tag
     *
     * An indentation, depending on the current xml-element-stack size, is written followed
     *  by the given xml element ("<" + xmlElement)
     * The xml element is added to the stack, then.
     *
     * @param[in] xmlElement Name of element to open
     * @return The OutputDevice for further processing
     */
    OutputDevice& openTag(const std::string& xmlElement);

    /** @brief Opens an XML tag
     *
     * Helper method which finds the correct string before calling openTag.
     *
     * @param[in] xmlElement Id of the element to open
     * @return The OutputDevice for further processing
     */
    OutputDevice& openTag(const SumoXMLTag& xmlElement);

    /** @brief Closes the most recently opened tag and optionally adds a comment
     *
     * The topmost xml-element from the stack is written into the stream
     *  as a closing element. Depending on the formatter used
     *  this may be something like "</" + element + ">" or "/>" or
     *  nothing at all.
     *
     * @return Whether a further element existed in the stack and could be closed
     * @todo it is not verified that the topmost element was closed
     */
    bool closeTag(const std::string& comment = "");

    /** @brief writes a line feed if applicable
     */
    void lf() {
        if (myFormatter->getType() == OutputFormatterType::XML) {
            getOStream() << "\n";
        }
    }

    /** @brief writes a named attribute
     *
     * The attribute is always written even with XML output. The isNull flag is only for tabular outputs.
     *
     * @param[in] attr The attribute (name)
     * @param[in] val The attribute value
     * @param[in] isNull Whether the value should be represented as None / null in output formats which support it
     * @param[in] escape Whether the value should be processed by the escaping mechanism to filter invalid characters
     * @return The OutputDevice for further processing
     */
    template <typename T, class ATTR_TYPE>
    OutputDevice& writeAttr(const ATTR_TYPE& attr, const T& val, const bool isNull = false, const bool escape = false) {
        if (myFormatter->getType() == OutputFormatterType::XML) {
            PlainXMLFormatter::writeAttr(getOStream(), attr, val, escape);
#ifdef HAVE_PARQUET
        } else if (myFormatter->getType() == OutputFormatterType::PARQUET) {
            static_cast<ParquetFormatter*>(myFormatter)->writeAttr(getOStream(), attr, val, isNull, escape);
#endif
        } else {
            static_cast<CSVFormatter*>(myFormatter)->writeAttr(getOStream(), attr, val, isNull, escape);
        }
        return *this;
    }

    /** @brief writes a named attribute unless null
     *
     * If isNull is true the attribute is not written with XML output. For tabular outputs the behavior is the same as writeAttr.
     *
     * @param[in] attr The attribute (name)
     * @param[in] val The attribute value
     * @param[in] isNull Whether the value should be filtered or represented as None / null in output formats which support it
     * @param[in] escape Whether the value should be processed by the escaping mechanism to filter invalid characters
     * @return The OutputDevice for further processing
     */
    template <typename T>
    OutputDevice& writeOptionalAttr(const SumoXMLAttr attr, const T& val, const bool isNull = false, const bool escape = false) {
        if (myFormatter->getType() == OutputFormatterType::XML && isNull) {
            return *this;
        }
        return writeAttr(attr, val, isNull, escape);
    }

    /** @brief writes a named attribute unless filtered
     *
     * @param[in] attr The attribute (name)
     * @param[in] val The attribute value
     * @param[in] attributeMask The filter that specifies whether the attribute shall be written
     * @param[in] isNull Whether the value should be represented as None / null in output formats which support it
     * @param[in] escape Whether the value should be processed by the escaping mechanism to filter invalid characters
     * @return The OutputDevice for further processing
     */
    template <typename T>
    OutputDevice& writeOptionalAttr(const SumoXMLAttr attr, const T& val, const SumoXMLAttrMask& attributeMask,
                                    const bool isNull = false, const bool escape = false) {
        assert(attributeMask.none() || (int)attr <= (int)attributeMask.size());
        if (attributeMask.none() || attributeMask.test(attr)) {
            return writeOptionalAttr(attr, val, isNull, escape);
        }
        return *this;
    }

    /** @brief writes a named attribute with a generating function unless filtered
     *
     * This function should be used if generating the value needs an expensive function call
     * which will not be executed if the value is filtered anyway.
     *
     * @param[in] attr The attribute (name)
     * @param[in] valFunc The function to generate the attribute value
     * @param[in] attributeMask The filter that specifies whether the attribute shall be written
     * @param[in] isNull Whether the value should be represented as None / null in output formats which support it
     * @param[in] escape Whether the value should be processed by the escaping mechanism to filter invalid characters
     * @return The OutputDevice for further processing
     */
    template <typename Func>
    OutputDevice& writeFuncAttr(const SumoXMLAttr attr, const Func& valFunc, const SumoXMLAttrMask& attributeMask,
                                const bool isNull = false, const bool escape = false) {
        assert((int)attr <= (int)attributeMask.size());
        if (attributeMask.none() || attributeMask.test(attr)) {
            if (myFormatter->getType() == OutputFormatterType::XML) {
                if (!isNull) {
                    PlainXMLFormatter::writeAttr(getOStream(), attr, valFunc(), escape);
                }
#ifdef HAVE_PARQUET
            } else if (myFormatter->getType() == OutputFormatterType::PARQUET) {
                static_cast<ParquetFormatter*>(myFormatter)->writeAttr(getOStream(), attr, valFunc(), isNull, escape);
#endif
            } else {
                static_cast<CSVFormatter*>(myFormatter)->writeAttr(getOStream(), attr, valFunc(), isNull, escape);
            }
        }
        return *this;
    }

    /** @brief writes a string attribute only if it is not the empty string and not the string "default"
     *
     * @param[in] attr The attribute (name)
     * @param[in] val The attribute value
     * @return The OutputDevice for further processing
     */
    OutputDevice& writeNonEmptyAttr(const SumoXMLAttr attr, const std::string& val) {
        if (val != "" && val != "default") {
            writeAttr(attr, val);
        }
        return *this;
    }

    OutputDevice& writeTime(const SumoXMLAttr attr, const SUMOTime val) {
        myFormatter->writeTime(getOStream(), attr, val);
        return *this;
    }

    /** @brief writes a preformatted tag to the device but ensures that any
     * pending tags are closed
     * @param[in] val The preformatted data
     * @return The OutputDevice for further processing
     */
    OutputDevice& writePreformattedTag(const std::string& val) {
        myFormatter->writePreformattedTag(getOStream(), val);
        return *this;
    }

    /// @brief writes padding (ignored for binary output)
    OutputDevice& writePadding(const std::string& val) {
        myFormatter->writePadding(getOStream(), val);
        return *this;
    }

    /** @brief Retrieves a message to this device.
     *
     * Implementation of the MessageRetriever interface. Writes the given message to the output device.
     *
     * @param[in] msg The msg to write to the device
     */
    void inform(const std::string& msg, const bool progress = false);


    /** @brief Abstract output operator
     * @return The OutputDevice for further processing
     */
    template <class T>
    OutputDevice& operator<<(const T& t) {
        getOStream() << t;
        postWriteHook();
        return *this;
    }

    void flush() {
        getOStream().flush();
    }

    bool wroteHeader() const {
        return myFormatter->wroteHeader();
    }

    void setExpectedAttributes(const SumoXMLAttrMask& expected, const int depth) {
        myFormatter->setExpectedAttributes(expected, depth);
    }

protected:
    /// @brief Returns the associated ostream
    virtual std::ostream& getOStream() = 0;

    /** @brief Called after every write access.
     *
     * Default implementation does nothing.
     */
    virtual void postWriteHook();


private:
    /// @brief map from names to output devices
    static std::map<std::string, OutputDevice*> myOutputDevices;

    /// @brief old console code page to restore after ending
    static int myPrevConsoleCP;

protected:
    const std::string myFilename;

    /// @brief The formatter for XML, CSV or Parquet
    OutputFormatter* myFormatter;

private:
    /// @brief Invalidated copy constructor.
    OutputDevice(const OutputDevice&) = delete;

    /// @brief Invalidated assignment operator.
    OutputDevice& operator=(const OutputDevice&) = delete;

};
