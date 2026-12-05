#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2015-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    update_templates.py
# @author  Jakob Erdmann
# @date    Jan 2025

"""
This script finds tools that should be added to templates.py
"""

import sys
from os import path
from templates import discoverAdditionalTools, generateToolTemplates

toolDir = path.join(path.dirname(__file__), '..')
candidates = discoverAdditionalTools(toolDir)
print("found %s tools that are not listed in templates.py" % len(candidates))

failed = generateToolTemplates(toolDir, candidates, False, testFailure=True, skipFailed=True)
if failed:
    print("%s tools fail at template generation:" % len(failed))
    print('\n'.join(failed), file=sys.stderr)
failedSet = set(failed)
missing = [f for f in candidates if f not in failedSet]
print("found %s usable tools:" % len(missing))
print('\n'.join(missing))
