#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2011-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    performance.py
# @author  Michael Behrisch
# @date    2023-10-02

"""Compare archived SUMO builds on one machine.

Each row reports the version, user CPU seconds, and peak sampled unique
memory (USS) in MiB. Memory requires psutil. The memory average uses runs
with a sample and is nan if no samples were available.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

try:
    import psutil
except ImportError:
    psutil = None

if os.name == "nt":
    import ctypes
    from ctypes import wintypes
else:
    import resource

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sumolib


def getVersions(versionDir):
    builds = []
    for directory in Path(versionDir).glob("bin*"):
        match = re.fullmatch(r"binv?(\d+_\d+_\d+)(?:\+(\d+)-([0-9a-fA-F]+))?", directory.name)
        if match is None:
            continue
        binary = directory / "sumo"
        if os.name == "nt" and binary.with_suffix(".exe").is_file():
            binary = binary.with_suffix(".exe")
        if not binary.is_file():
            continue
        release, distance, commit = match.groups()
        version = release.replace("_", ".")
        if distance is not None:
            version += f"+{distance}-{commit}"
        builds.append((tuple(map(int, release.split("_"))), int(distance or 0), version, binary))
    return [(version, binary) for _, _, version, binary in sorted(builds)]


def getWindowsUserTime(process):
    getProcessTimes = ctypes.WinDLL("kernel32", use_last_error=True).GetProcessTimes
    getProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    getProcessTimes.restype = wintypes.BOOL
    creation, exitTime, kernel, user = (wintypes.FILETIME() for _ in range(4))
    # Popen retains the process handle after wait(). A lookup by PID can fail once the process exits.
    if not getProcessTimes(process._handle, ctypes.byref(creation), ctypes.byref(exitTime),
                           ctypes.byref(kernel), ctypes.byref(user)):
        raise ctypes.WinError(ctypes.get_last_error())
    return (user.dwHighDateTime * 2 ** 32 + user.dwLowDateTime) / 10 ** 7


def measure(binary, config):
    before = 0. if os.name == "nt" else resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime
    cmd = [str(binary), "-c", config]
    peak = None
    with subprocess.Popen(cmd, stdout=subprocess.DEVNULL) as process:
        if psutil is not None:
            try:
                monitored = psutil.Process(process.pid)
                while process.poll() is None:
                    memory = monitored.memory_full_info().uss
                    peak = memory if peak is None else max(peak, memory)
                    try:
                        process.wait(timeout=0.1)
                    except subprocess.TimeoutExpired:
                        pass
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        status = process.wait()
        if status:
            raise subprocess.CalledProcessError(status, cmd)
        if os.name == "nt":
            cpu = getWindowsUserTime(process)
        else:
            cpu = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime - before
    return cpu, peak


def average(samples):
    if not samples:
        return float("nan")
    samples = sorted(samples)
    if len(samples) > 4:
        samples = samples[1:-1]
    return sum(samples) / len(samples)


def main():
    parser = sumolib.options.ArgumentParser(description=__doc__)
    parser.add_argument("cfg", nargs="+", help="SUMO configurations to run")
    parser.add_argument("-d", "--version-dir", default=".history", help="where to find SUMO versions")
    parser.add_argument("-r", "--repeat", type=int, default=5, help="number of runs")
    options = parser.parse_args()
    if options.repeat < 1:
        parser.error("--repeat must be positive")
    versions = getVersions(options.version_dir)
    if not versions:
        parser.error(f"no SUMO builds found in '{options.version_dir}'")
    for config in options.cfg:
        for version, binary in versions:
            runs = [measure(binary, config) for _ in range(options.repeat)]
            cpu = average([time for time, _ in runs])
            memory = average([peak for _, peak in runs if peak is not None])
            print(f"{version} {cpu:.2f} {memory / 2 ** 20:.2f}")


if __name__ == "__main__":
    main()
