#!/usr/bin/env python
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

# @file    runner.py
# @author  Michael Behrisch
# @date    2026-12-10

import os
import sys
tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
sys.path.append(tools)
sys.path.append(os.path.join(tools, 'import', 'railml'))
import sumolib  # noqa
import railml_import  # noqa

railml_import.discardUnusedStops("input_stops.xml", "input_routes.rou.xml", "used_stops.xml", True)
for stop in sumolib.xml.parse("used_stops.xml", "trainStop"):
    print(stop.id)
