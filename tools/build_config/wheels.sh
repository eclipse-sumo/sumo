#!/bin/bash
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    wheels.sh
# @author  Michael Behrisch
# @date    2024-06-13

publish_wheel_log() (
    local log=${LOG:-}
    [[ -n "$log" ]] || return 0
    [[ "$log" == /* ]] || log=$start_dir/$log
    cd -- "${log%/*}" 2>/dev/null || return 0
    [[ -d sumo && -x sumo && -f wheel.log && -e upload.sh ]] || return 0

    # The daily report upload extracts the log into the daily directory.
    local report="wheel-$(uname -s)-$(uname -m)"
    cp wheel.log "$report.log" &&
        COPYFILE_DISABLE=1 tar -czf "$report-report.tar.gz" "$report.log" &&
        ./upload.sh "$report-report.tar.gz"
)

start_dir=$PWD
trap 'publish_wheel_log || echo "Could not upload the wheel build log: $LOG" >&2' EXIT

# Does the nightly git pull on the Linux / macOS server and then runs the wheel build
PREFIX=$1
LOG=$PREFIX/wheel.log

cd $PREFIX/sumo
git clean -f -x -d -q . &> $LOG || (echo "git clean failed"; tail -10 $LOG)
git pull >> $LOG 2>&1 || (echo "git pull failed"; tail -10 $LOG)
shift
for platform in $*; do
    ./tools/build_config/build_wheels.sh $platform >> $LOG 2>&1;
done
if test -e $PREFIX/upload.sh; then
    for f in wheelhouse/*.whl; do
        $PREFIX/upload.sh $f
    done
fi
