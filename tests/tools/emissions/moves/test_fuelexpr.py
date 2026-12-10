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

# @file    test_fuelexpr.py
# @author  Justin Stewart
# @date    2026-11-20

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'tools'))
from emissions.moves import fuelexpr  # noqa: E402


class TestFuelExpr(unittest.TestCase):

    def test_fuelexpr_rejects_code(self):
        # Expressions come from a downloaded database; anything that is not
        # arithmetic on fuel properties must be refused, never executed.
        for bad in ("__import__('os').getcwd()", "().__class__", "open('x')",
                    "[1][0]", "lambda: 1", "RVP; 1", "sulfurLevel.real", "unknown + 1"):
            with self.assertRaises(ValueError, msg=bad):
                fuelexpr.evaluate(bad, {"RVP": 1.0, "sulfurLevel": 2.0})

    def test_fuelexpr_matches_known_forms(self):
        props = {"ETOHVolume": 10.0, "RVP": 9.0, "sulfurLevel": 30.0}
        self.assertAlmostEqual(fuelexpr.evaluate("exp(0.5*ln(ETOHVolume))", props), math.sqrt(10.0))
        self.assertEqual(fuelexpr.evaluate("least(10,ETOHVolume)-greatest(RVP,2)", props), 1.0)
        self.assertAlmostEqual(fuelexpr.evaluate("5.5e-05*RVP*RVP-(-2)", props), 5.5e-05 * 81 + 2)

    def test_fuelexpr_if_is_lazy_and_case_insensitive(self):
        # MOVES writes both if( and IF(; the untaken branch (ln of a negative
        # number here) must not be evaluated.
        props = {"sulfurLevel": 40.0}
        self.assertEqual(fuelexpr.evaluate("if(sulfurLevel>30,1,ln(-1))", props), 1.0)
        self.assertEqual(fuelexpr.evaluate("IF(sulfurLevel<=30 AND sulfurLevel>=0,ln(-1),7)", props), 7.0)
        self.assertEqual(fuelexpr.evaluate("if(sulfurLevel>30 and sulfurLevel<50,2,3)", props), 2.0)

    def test_fuelexpr_depth_limited(self):
        with self.assertRaises(ValueError):
            fuelexpr.evaluate("(" * 5000 + "1" + ")" * 5000, {})

    def test_arithmetic_errors_are_value_errors(self):
        # the importer names the class of a ValueError; a bare ZeroDivisionError or OverflowError would be a traceback
        for bad, props in (("1/x", {"x": 0.0}), ("exp(1000)", {}), ("least(1, x)", {"x": "a"}),
                           ("x-1", {"x": None})):
            with self.assertRaisesRegex(ValueError, "cannot evaluate fuel expression", msg=bad):
                fuelexpr.evaluate(bad, props)


if __name__ == "__main__":
    unittest.main()
