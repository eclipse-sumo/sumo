/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2005-2026 German Aerospace Center (DLR) and others.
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
/// @file    SysUtils.cpp
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @date    Tue, 29.05.2005
///
// A few system-specific functions
/****************************************************************************/
#include <config.h>

#include <stdlib.h>
#include <sys/types.h>
#include <sys/stat.h>
#include "StringUtils.h"
#include "SysUtils.h"

#ifndef WIN32
#include <cerrno>
#include <fcntl.h>
#include <spawn.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
extern char** environ;
#if defined(__GLIBC_PREREQ) && defined(__USE_GNU)
#if __GLIBC_PREREQ(2, 34)
#define HAVE_SPAWN_CLOSEFROM
#endif
#endif
#else
#include <windows.h>
#define stat _stat
#endif

// ===========================================================================
// member method definitions
// ===========================================================================

long
SysUtils::getCurrentMillis() {
#ifndef WIN32
    timeval current;
    gettimeofday(&current, 0);
    long nanosecs =
        (long) current.tv_sec * 1000L + (long) current.tv_usec / 1000L;
    return nanosecs;
#else
    LARGE_INTEGER val, val2;
    BOOL check = QueryPerformanceCounter(&val);
    check = QueryPerformanceFrequency(&val2);
    return (long)(val.QuadPart * 1000 / val2.QuadPart);
#endif
}


#ifdef WIN32
long
SysUtils::getWindowsTicks() {
    return (long) GetTickCount();
}
#endif


unsigned long
SysUtils::runHiddenCommand(const std::string& cmd) {
#ifdef WIN32
    // code inspired by http://www.codeproject.com/Articles/2537/Running-console-applications-silently
    STARTUPINFO StartupInfo;
    PROCESS_INFORMATION ProcessInfo;
    unsigned long rc;

    memset(&StartupInfo, 0, sizeof(StartupInfo));
    StartupInfo.cb = sizeof(STARTUPINFO);
    StartupInfo.dwFlags = STARTF_USESHOWWINDOW;
    StartupInfo.wShowWindow = SW_HIDE;

    // "/c" option - Do the command then terminate the command window
    std::string winCmd = "CMD.exe /c " + StringUtils::transcodeLocal(cmd, true);
    char* args = new char[winCmd.size() + 1];
    args[0] = 0;
    strcpy(args, winCmd.c_str());
    if (!CreateProcess(nullptr, args, nullptr, nullptr, FALSE,
                       CREATE_NEW_CONSOLE, nullptr, nullptr, &StartupInfo, &ProcessInfo)) {
        delete[] args;
        return (unsigned long)GetLastError();
    }

    WaitForSingleObject(ProcessInfo.hProcess, INFINITE);
    if (!GetExitCodeProcess(ProcessInfo.hProcess, &rc)) {
        rc = 0;
    }

    CloseHandle(ProcessInfo.hThread);
    CloseHandle(ProcessInfo.hProcess);

    delete[] args;
    return rc;
#else
    return (unsigned long)system(cmd.c_str());
#endif
}


bool
SysUtils::startHiddenProcess(const std::filesystem::path& executable, const std::filesystem::path& filename) {
#ifdef WIN32
    // Windows paths cannot contain double quotes.
    const std::wstring& program = executable.native();
    const std::wstring& file = filename.native();
    if (program.find(L'"') != std::wstring::npos || file.find(L'"') != std::wstring::npos) {
        return false;
    }
    std::wstring command = L"\"" + program + L"\" \"" + file + L"\"";
    STARTUPINFOW startup = {};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION process = {};
    if (!CreateProcessW(program.c_str(), command.data(), nullptr, nullptr, FALSE,
                        CREATE_NO_WINDOW, nullptr, nullptr, &startup, &process)) {
        return false;
    }
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
#else
    char* arguments[] = {const_cast<char*>(executable.c_str()), const_cast<char*>(filename.c_str()), nullptr};
    pid_t process;
    posix_spawn_file_actions_t actions;
    if (posix_spawn_file_actions_init(&actions) != 0) {
        return false;
    }
    // Keep simulation file descriptors and TraCI sockets in the parent.
    int result = 0;
#ifdef POSIX_SPAWN_CLOEXEC_DEFAULT
    posix_spawnattr_t attributes;
    if (posix_spawnattr_init(&attributes) != 0) {
        posix_spawn_file_actions_destroy(&actions);
        return false;
    }
    result = posix_spawnattr_setflags(&attributes, POSIX_SPAWN_CLOEXEC_DEFAULT);
    for (int fd = STDIN_FILENO; fd <= STDERR_FILENO && result == 0; ++fd) {
        if (fcntl(fd, F_GETFD) != -1) {
            result = posix_spawn_file_actions_addinherit_np(&actions, fd);
        } else {
            result = posix_spawn_file_actions_addopen(&actions, fd, "/dev/null",
                     fd == STDIN_FILENO ? O_RDONLY : O_WRONLY, 0);
        }
    }
    if (result == 0) {
        result = posix_spawnp(&process, executable.c_str(), &actions, &attributes, arguments, environ);
    }
    posix_spawnattr_destroy(&attributes);
#else
#ifdef HAVE_SPAWN_CLOSEFROM
    result = posix_spawn_file_actions_addclosefrom_np(&actions, STDERR_FILENO + 1);
#else
    // Older Unix libraries only offer a close action for individual descriptors.
    const long limit = sysconf(_SC_OPEN_MAX);
    if (limit < 0) {
        result = errno != 0 ? errno : EINVAL;
    }
    for (int fd = STDERR_FILENO + 1; fd < limit && result == 0; ++fd) {
        const int flags = fcntl(fd, F_GETFD);
        if (flags != -1 && (flags & FD_CLOEXEC) == 0) {
            result = posix_spawn_file_actions_addclose(&actions, fd);
        }
    }
#endif
    if (result == 0) {
        result = posix_spawnp(&process, executable.c_str(), &actions, nullptr, arguments, environ);
    }
#endif
    posix_spawn_file_actions_destroy(&actions);
    if (result != 0) {
        return false;
    }
    std::thread([process]() {
        while (waitpid(process, nullptr, 0) == -1 && errno == EINTR) {
        }
    }).detach();
#endif
    return true;
}


long long
SysUtils::getModifiedTime(const std::string& fname) {
    struct stat result;
    if (stat(fname.c_str(), &result) == 0) {
        return result.st_mtime;
    }
    return -1;
}


/****************************************************************************/
