#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
# @author  Justin Stewart
# @date    2026-12-09

"""
Runs the unittest suite of the MOVES import tool and emission model (tests/tools/emissions/moves) on its synthetic
data, with the binaries of this tree (bin/sumo, duarouter, emissionsMap, emissionsDrivingCycle). Only the summary
is printed (verbosity 0), so the expected output does not depend on the number of tests.
"""
import os
import sys
import unittest

SUITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'moves')

if __name__ == "__main__":
    tests = unittest.defaultTestLoader.discover(SUITE, pattern='test_*.py', top_level_dir=SUITE)
    result = unittest.TextTestRunner(verbosity=0).run(tests)
    sys.exit(0 if result.wasSuccessful() else 1)
