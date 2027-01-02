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
/// @file    UtilExceptions.h
/// @author  Daniel Krajzewicz
/// @author  Christian Roessel
/// @author  Michael Behrisch
/// @author  Felix Brack
/// @date    Mon, 17 Dec 2001
///
// Exceptions for used by some utility classes
/****************************************************************************/
#pragma once
#include <config.h>

#include <cassert>
#include <string>
#include <stdexcept>

// ===========================================================================
// class definitions
// ===========================================================================
/**
 * ProcessError
 * The base class for all exceptions in SUMO. The reason itself can either be
 * reported before throwing the exception or in the message parameter.
 */
class ProcessError : public std::runtime_error {

public:
    /// @brief exit code of the applications for errors on command line parsing
    static const int EXIT_COMMAND_LINE = 2;

    /// @brief exit code of the applications for errors on creating the TraCI server socket
    static const int EXIT_TRACI_SOCKET = 3;

    /// @brief constructor
    ProcessError();

    /// @brief parameter constructor
    ProcessError(const std::string& msg, const int exitCode = 1);

    /// @brief get the exit code an application shall return for this error
    int getExitCode() const {
        return myExitCode;
    }

    /// @brief get trace
    const std::string& getTrace() const;

private:
    /// @brief exception trace
    std::string myTrace;

    /// @brief exit code of the application
    const int myExitCode;

    /// @brief process trace
    void processTrace();
};


/**
 * InvalidArgument
 * Thrown when an argument was not proper in the current context.
 * A message will be supplied.
 */
class InvalidArgument : public ProcessError {

public:
    /// @brief constructor
    InvalidArgument(const std::string& message);
};


/**
 * EmptyData
 * Thrown when data required by a method is missing
 */
class EmptyData : public ProcessError {

public:
    /// @brief constructor
    EmptyData();
};


/**
 * FormatException
 * Thrown when a string that shall be converted into
 * something else contained the wrong characters
 */
class FormatException : public ProcessError {

public:
    /// @brief constructor
    FormatException(const std::string& msg);
};


/**
 * NumberFormatException
 * Thrown when the string that shall be converted into a
 * numerical representation has any other characters then
 * digits and a dot
 */
class NumberFormatException : public FormatException {

public:
    /// @brief constructor
    NumberFormatException(const std::string& data);
};


/**
 * TimeFormatException
 * Thrown when the string that shall be converted into a
 * time representation HH:MM:SS isn't valid
 */
class TimeFormatException : public FormatException {

public:
    /// @brief constructor
    TimeFormatException(const std::string& data);
};


/**
 * BoolFormatException
 * Thrown when the string that shall be converted into a
 * boolean does not match
 */
class BoolFormatException : public FormatException {

public:
    /// @brief constructor
    BoolFormatException(const std::string& data);
};


/**
 * OutOfBoundsException
 * Thrown when an array element out of the array's
 * bounderies is accessed
 */
class OutOfBoundsException : public ProcessError {

public:
    /// @brief constructor (default message: "Out Of Bounds")
    OutOfBoundsException();

    /// @brief constructor
    OutOfBoundsException(const std::string& msg);
};


/**
 * UnknownElement
 * Thrown when a named element is tried to be accessed
 * which is not known to the container
 */
class UnknownElement : public ProcessError {

public:
    /// @brief constructor
    UnknownElement();

    /// @brief constructor
    UnknownElement(const std::string& msg);
};

/**
 * IOError
 */
class IOError : public ProcessError {

public:
    /// @brief constructor
    IOError(const std::string& message);
};

/// define SOFT_ASSERT raise an assertion in debug mode everywhere except on the windows test server
#ifdef MSVC_TEST_SERVER
#ifdef _DEBUG
#define SOFT_ASSERT(expr) if (!(expr)) {throw ProcessError("should not happen");}
#else
#define SOFT_ASSERT(expr)
#endif
#else
#define SOFT_ASSERT(expr) assert(expr);
#endif
