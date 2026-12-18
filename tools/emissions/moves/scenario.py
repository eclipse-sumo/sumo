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

# @file    scenario.py
# @author  Justin Stewart
# @date    2026-11-20

"""
Plain data types that describe one MOVES run for the import tool: the vehicle
class, the weather conditions and the place/time scenario.

    cls = ClassKey.parse("21_20_1_1_2018")
    sc = Scenario(26161, 2024, 5, 5, [Condition(0, 60.0, 50.0, None)], [0] * 24)
"""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class ClassKey:
    """One MOVES vehicle class: source type, regulatory class, fuel, engine technology, model year."""
    sourceType: int
    regClass: int
    fuelType: int
    engTech: int
    modelYear: int

    def name(self):
        return "%d_%d_%d_%d_%d" % (self.sourceType, self.regClass, self.fuelType, self.engTech, self.modelYear)

    @classmethod
    def parse(cls, s):
        parts = s.split("_")
        if len(parts) != 5:
            raise ValueError("class key %r: expected sourceType_regClass_fuelType_engTech_modelYear" % s)
        try:
            return cls(*[int(p) for p in parts])
        except ValueError:
            raise ValueError("class key %r: all five fields must be integers" % s) from None


@dataclass
class Condition:
    """Weather. pressure_inhg None means the county default barometric pressure."""
    id: int
    tempF: float
    rh: float
    pressure_inhg: Optional[float] = None


@dataclass
class Scenario:
    """Where and when. dayType is 5 for weekday, 2 for weekend (MOVES dayID).

    hourToCondition has 24 entries (index = MOVES hourID - 1) holding Condition ids.
    im=False switches inspection/maintenance off, as if every coverage row had useIMyn='N'.
    """
    county: int
    year: int
    month: int
    dayType: int
    conditions: List[Condition] = field(default_factory=list)
    hourToCondition: List[int] = field(default_factory=lambda: [0] * 24)
    im: bool = True

    def __post_init__(self):
        if len(self.hourToCondition) != 24:
            raise ValueError("hourToCondition needs 24 entries, got %d" % len(self.hourToCondition))
        known = {c.id for c in self.conditions}
        for cid in self.hourToCondition:
            if cid not in known:
                raise ValueError("hourToCondition refers to unknown condition id %r" % (cid,))
