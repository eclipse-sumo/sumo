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

# @file    opmode.py
# @author  Justin Stewart
# @date    2026-11-20

"""
Reference implementation of the MOVES per-second operating-mode rules (design
spec section 5.4). Used to produce expected values for the C++ tests and the
fidelity suite.

    assign_modes(speeds_mph, slopes_rad, Physics(A, B, C, mass, fixedMassFactor))

returns one mode per second: 501 (stopped), 1 (idle/creep), 0 (braking) or a
speed/VSP bin mode. Slopes are in radians; convert grade % with atan(grade/100).
"""
import math
from dataclasses import dataclass

G = 9.81
MPH = 0.44704  # m/s per mph

# (speed class lower edge mph, ((VSP lower edge, mode), ...)); a bin covers [its edge, next edge).
_SPEED_CLASSES = (
    (1.0, ((-math.inf, 11), (0.0, 12), (3.0, 13), (6.0, 14), (9.0, 15), (12.0, 16))),
    (25.0, ((-math.inf, 21), (0.0, 22), (3.0, 23), (6.0, 24), (9.0, 25), (12.0, 27),
            (18.0, 28), (24.0, 29), (30.0, 30))),
    (50.0, ((-math.inf, 33), (6.0, 35), (12.0, 37), (18.0, 38), (24.0, 39), (30.0, 40))),
)

# Tire-wear speed bins: operatingMode opModeIDs 401-416 (speedLower in mph); 400 is the
# table's speed-less "idle" row and is never produced by the bins.
_TIRE_EDGES = (0.0, 2.5, 7.5, 12.5, 17.5, 22.5, 27.5, 32.5, 37.5, 42.5, 47.5, 52.5, 57.5, 62.5, 67.5, 72.5)


@dataclass
class Physics:
    A: float
    B: float
    C: float
    mass: float
    fixedMassFactor: float


def _vsp_bin(speed, vsp):
    cls = None
    for lower, bins in _SPEED_CLASSES:
        if speed >= lower:
            cls = bins
    mode = None
    for lower, m in cls:
        if vsp >= lower:
            mode = m
    return mode


def assign_modes(speeds_mph, slopes_rad, phys):
    """Operating mode for every whole second of a trace (see module docstring)."""
    n = len(speeds_mph)
    grade = [G / MPH * math.sin(s) for s in slopes_rad]

    def at(j):
        # a missing earlier second gives At = 0: no speed change and no grade term
        if j < 1:
            return 0.0
        return speeds_mph[j] - speeds_mph[j - 1] + grade[j]

    out = []
    for i in range(n):
        v = speeds_mph[i]
        if v == 0:
            out.append(501)
            continue
        if v < 1.0:
            out.append(1)
            continue
        at0, at1, at2 = at(i), at(i - 1), at(i - 2)
        if at0 <= -2.0 or (at0 < -1.0 and at1 < -1.0 and at2 < -1.0):
            out.append(0)
            continue
        dv = speeds_mph[i] - speeds_mph[i - 1] if i >= 1 else 0.0
        vm = v * MPH
        vsp = (vm * (phys.A + vm * (phys.B + phys.C * vm)) + phys.mass * vm * dv * MPH
               + phys.mass * G * math.sin(slopes_rad[i]) * vm) / phys.fixedMassFactor
        out.append(_vsp_bin(v, vsp))
    return out


def running_mode(m):
    """Mode used for exhaust rates: stopped (501) counts as idle (1)."""
    return 1 if m == 501 else m


def tire_mode(speed_mph):
    """Tire-wear opModeID (400-416) from the speed bin, lower edge inclusive; 400 at exactly 0 (standing still)."""
    if speed_mph == 0:
        return 400
    mode = 401
    for k, edge in enumerate(_TIRE_EDGES):
        if speed_mph >= edge:
            mode = 401 + k
    return mode
