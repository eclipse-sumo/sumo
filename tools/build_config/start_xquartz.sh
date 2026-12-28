#!/bin/bash
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    start_xquartz.sh
# @author  Michael Behrisch
# @date    2026-12-28

# This script installs XQuartz (if missing) and starts it on a headless macOS CI runner. Callers need to set
# DISPLAY=:0 and LIBGL_ALWAYS_INDIRECT=1 afterwards.

[[ -x /opt/X11/bin/xdpyinfo ]] || brew install --cask xquartz || exit 1

# indirect GLX is the only mode that works on the headless runner (direct rendering fails with GLXBadFBConfig)
defaults write org.xquartz.X11 enable_iglx -bool true
x_up() { /opt/X11/bin/xdpyinfo -display :0 >/dev/null 2>&1; }
for attempt in 1 2 3; do
    open -a XQuartz
    for i in $(seq 40); do x_up && break; sleep 1; done
    # the display has been seen to vanish right after coming up, so require it to be stable
    sleep 5
    x_up && break
    echo "XQuartz not stable on attempt $attempt, restarting"
    pkill -x X11.bin; pkill -x Xquartz; pkill -x xinit; sleep 3
done
x_up || exit 1
