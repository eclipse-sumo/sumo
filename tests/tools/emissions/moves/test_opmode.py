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

# @file    test_opmode.py
# @author  Justin Stewart
# @date    2026-11-20

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'tools'))
from emissions.moves import opmode  # noqa: E402
from emissions.moves.opmode import Physics, assign_modes, running_mode, tire_mode  # noqa: E402

# Synthetic physics: shipped tests never carry EPA-derived coefficients.
PHYS = Physics(0.1, 0.002, 0.0005, 1.5, 1.5)
FLAT = 0.0


def vsp(v_mph, a_mph_s=0.0, slope=0.0, p=PHYS):
    v = v_mph * 0.44704
    return (v * (p.A + v * (p.B + p.C * v)) + p.mass * v * a_mph_s * 0.44704
            + p.mass * 9.81 * math.sin(slope) * v) / p.fixedMassFactor


class TestOpMode(unittest.TestCase):

    def test_brake_at_exactly_minus_two(self):
        # Hard braking is inclusive at -2 mph/s: the one-second rule uses <=.
        self.assertEqual(assign_modes([30.0, 28.0], [FLAT] * 2, PHYS)[1], 0)
        self.assertNotEqual(assign_modes([30.0, 28.01], [FLAT] * 2, PHYS)[1], 0)

    def test_three_second_rule_is_strict(self):
        # Sustained braking needs At < -1 on three consecutive seconds; exactly -1.0 is not braking.
        mild = assign_modes([40.0, 39.0, 38.0, 37.0], [FLAT] * 4, PHYS)
        self.assertNotEqual(mild[3], 0)
        hard = assign_modes([40.0, 38.99, 37.98, 36.97], [FLAT] * 4, PHYS)
        self.assertEqual(hard[3], 0)
        # only two seconds of braking so far: not yet braking
        self.assertNotEqual(hard[2], 0)

    def test_idle_precedence_over_braking(self):
        # A hard stop to 0 mph is stopped (501), not braking: speed rules outrank At rules.
        self.assertEqual(assign_modes([10.0, 0.0], [FLAT] * 2, PHYS)[1], 501)

    def test_creep_below_one_mph_is_idle(self):
        self.assertEqual(assign_modes([0.5, 0.5], [FLAT] * 2, PHYS)[1], 1)
        # also when decelerating hard into creep
        self.assertEqual(assign_modes([5.0, 0.5], [FLAT] * 2, PHYS)[1], 1)

    def test_bin_edges(self):
        # speed class edges are lower-inclusive
        self.assertEqual(assign_modes([1.0, 1.0], [FLAT] * 2, PHYS)[1] // 10, 1)
        self.assertEqual(assign_modes([25.0, 25.0], [FLAT] * 2, PHYS)[1] // 10, 2)
        self.assertEqual(assign_modes([50.0, 50.0], [FLAT] * 2, PHYS)[1] // 10, 3)
        # VSP edges go to the upper bin: choose physics so VSP is exactly the edge (power of two math)
        p = Physics(0.0, 0.0, 0.0, 1.0, 1.0)
        v_mph = 10.0
        v = v_mph * 0.44704
        # VSP = m*v*g*sin(theta)/f -> pick theta so VSP == edge within double rounding, then nudge
        for edge, below, above in ((0.0, 11, 12), (3.0, 12, 13), (6.0, 13, 14), (9.0, 14, 15), (12.0, 15, 16)):
            slope = math.asin(edge / (v * 9.81)) if edge else 0.0
            self.assertEqual(assign_modes([v_mph, v_mph], [slope - 1e-6] * 2, p)[1], below if edge else 11)
            self.assertEqual(assign_modes([v_mph, v_mph], [slope + 1e-6] * 2, p)[1], above)
        # exact-edge VSP values (no rounding slack) go to the upper bin
        for speed, edge, below, above in ((10.0, 3.0, 12, 13), (30.0, 18.0, 27, 28),
                                          (60.0, 6.0, 33, 35), (60.0, 30.0, 39, 40)):
            self.assertEqual(opmode._vsp_bin(speed, edge), above)
            self.assertEqual(opmode._vsp_bin(speed, edge - 1e-9), below)
        # exactly zero VSP at speed class 25-50: zero power, upper bin 22
        self.assertEqual(assign_modes([30.0, 30.0], [FLAT] * 2, p)[1], 22)
        # high-speed class has a 6 edge and nothing below it
        self.assertEqual(assign_modes([60.0, 60.0], [-0.05] * 2, p)[1], 33)

    def test_all_vsp_bins_reachable(self):
        p = Physics(0.0, 0.0, 0.0, 1.0, 1.0)
        for speed, expected in ((10.0, [11, 12, 13, 14, 15, 16]),
                                (30.0, [21, 22, 23, 24, 25, 27, 28, 29, 30]),
                                (60.0, [33, 35, 37, 38, 39, 40])):
            edges = {10.0: (-1, 0, 3, 6, 9, 12), 30.0: (-1, 0, 3, 6, 9, 12, 18, 24, 30),
                     60.0: (0, 6, 12, 18, 24, 30)}[speed]
            v = speed * 0.44704
            got = []
            for e in edges:
                s = math.asin((e + 0.01) / (v * 9.81))
                got.append(assign_modes([speed, speed], [s] * 2, p)[1])
            self.assertEqual(got, expected)

    def test_never_26_or_36(self):
        seen = set()
        for speed in (10, 30, 60, 90):
            for slope in [x / 100.0 for x in range(-30, 31)]:
                seen.update(assign_modes([speed, speed], [slope] * 2, PHYS))
        self.assertFalse(seen & {26, 36})

    def test_grade_enters_braking_and_vsp(self):
        # Down a -4 % grade with dv = -1.2 mph/s: At = dv + 9.81/0.44704*sin(atan(-0.04)) = -2.08 <= -2.
        slope = math.atan(-0.04)
        flat = assign_modes([40.0, 38.8], [FLAT] * 2, PHYS)[1]
        down = assign_modes([40.0, 38.8], [slope] * 2, PHYS)[1]
        self.assertNotEqual(flat, 0)
        self.assertEqual(down, 0)
        # grade also feeds VSP: a climb moves the same speed into a higher bin
        up = assign_modes([40.0, 40.0], [math.atan(0.06)] * 2, PHYS)[1]
        self.assertGreater(up, assign_modes([40.0, 40.0], [FLAT] * 2, PHYS)[1])

    def test_first_second_has_zero_accel(self):
        # No earlier second: At = 0 (grade term dropped too) and dv = 0 in VSP, even on a steep downhill.
        first = assign_modes([40.0], [math.atan(-0.2)], PHYS)[0]
        self.assertNotEqual(first, 0)
        # same slope, steady speed: identical VSP, so identical mode
        self.assertEqual(first, assign_modes([40.0, 40.0], [math.atan(-0.2)] * 2, PHYS)[0])
        # the first second ignores speed history: VSP uses a = 0, grade only
        p = Physics(0.0, 0.0, 0.0, 1.0, 1.0)
        self.assertEqual(assign_modes([40.0], [0.0], p)[0], 22)

    def test_running_mode(self):
        self.assertEqual(running_mode(501), 1)
        for m in (0, 1, 11, 40):
            self.assertEqual(running_mode(m), m)

    def test_tire_mode_bins(self):
        # Edges are the operatingMode speedLower/speedUpper (mph) of opModeIDs 401-416, lower-inclusive.
        self.assertEqual(tire_mode(0.0), 400)   # MOVES rates standing still apart, as the C++ model does
        self.assertEqual(tire_mode(1e-9), 401)
        self.assertEqual(tire_mode(2.49), 401)
        self.assertEqual(tire_mode(2.5), 402)
        self.assertEqual(tire_mode(30.0), 407)
        self.assertEqual(tire_mode(35.0), 408)
        self.assertEqual(tire_mode(72.49), 415)
        self.assertEqual(tire_mode(72.5), 416)
        self.assertEqual(tire_mode(120.0), 416)


if __name__ == '__main__':
    unittest.main()
