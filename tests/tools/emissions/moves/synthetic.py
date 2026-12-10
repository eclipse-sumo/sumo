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

# @file    synthetic.py
# @author  Justin Stewart
# @date    2026-11-20

"""
Writes a fictional MOVES data directory (the format of tools/emissions/moves/datadir.py) for the C++
tests. Every number is invented so that a test can read the operating mode straight off the output:

* co2_gh = 3.6 * opMode, so CO2 in mg/s equals the mode id; the other pollutants are fixed multiples of
  that (CO 2x, HC 3x, NOx 4x, PMx 5x), energy_kJh = 3600 * opMode.
* fuel_gh is energy over the class's energy content (gasoline 40 MJ/kg, CNG 50) and fuel_mlh that over the
  density (gasoline 700 g/l, CNG none: empty). The flex-fuel class has a fuel_gh that is NOT its energy over any
  one content (a mix of two fuels, as in MOVES): FUEL must be read from the column, not derived from the energy.
* Condition 1 (hours 1-23) has every rate multiplied by 10, so a result that is 10x the mode id means the
  wrong hour's condition was used. Hour 0 is condition 0.
* Start exhaust (starts.csv, per start): co2_g = opMode (101-108), the other pollutants the same multiples as running
  (CO 2x, HC 3x, NOx 4x, PMx 5x), energy_kJ = 10 * opMode, fuel from that energy as for running (the flex-fuel class
  keeps its own column ratio); condition 1 again x10. A start of opMode 108 in hour 0 is CO2 108 g = 108,000 mg.
* soak.csv: fraction 0.5 for opMode 101 and 0.5 for 108 in every hour, the others 0, so the expected mix of a
  start without a soak time is CO2 0.5 * 101 + 0.5 * 108 = 104.5 g (x10 in condition 1).
* Brake and tire wear (wear.csv, g/h of PM2.5 per opMode): brake pm25_gh = 3.6 * (1000 + opMode) for every running
  opMode and 501, so brake PM in mg/s is 1000 + the mode id (501 standing still reads 1501, not idle's 1001); tire
  pm25_gh = 3.6 * (2000 + opMode) for 400-416 (mg/s 2000 + the mode id); condition 1 again x10.
* pm10.csv (PM10/PM2.5 ratios): exhaust_running 1.5, exhaust_start 1.25, brake 2, tire 4 for every class.
"""
import os

PHYSICS = (0.1, 0.002, 0.0005, 1.5, 1.5)   # A, B, C, mass, fixedMassFactor
GASOLINE = "21_20_1_1_2018"
ELECTRIC = "21_20_9_30_2024"
CNG = "21_20_3_1_2018"   # fuel 3: fuel mass but no volume (no density), as in MOVES
FLEX = "21_20_5_1_2018"  # fuel 5: usage-weighted fuel mass and volume
ENERGY_CONTENT = 40.0    # MJ/kg
CNG_ENERGY_CONTENT = 50.0
DENSITY = 700.0          # g/l
FLEX_GRAMS_PER_MODE = 100.0   # fuel_gh per mode id (gasoline's would be 90): deliberately not energy / any content
FLEX_ML_PER_MODE = 140.0
CONDITION_SCALE = {0: 1.0, 1: 10.0}
START_MODES = tuple(range(101, 109))
START_ENERGY_PER_MODE = 10.0   # energy_kJ per start per opMode id
SOAK_FRACTIONS = {101: 0.5, 108: 0.5}
RUNNING_MODES = (0, 1, 11, 12, 13, 14, 15, 16, 21, 22, 23, 24, 25, 27, 28, 29, 30, 33, 35, 37, 38, 39, 40)
BRAKE_MODES = RUNNING_MODES + (501,)
TIRE_MODES = tuple(range(400, 417))
BRAKE_BASE = 1000.0   # brake PM2.5 mg/s = BRAKE_BASE + opMode
TIRE_BASE = 2000.0    # tire PM2.5 mg/s = TIRE_BASE + opMode
PM10_RATIOS = (1.5, 1.25, 2.0, 4.0)   # exhaust_running, exhaust_start, brake, tire
METADATA = (("moves_version", "MOVES6.0.0"), ("db_name", "movesdb_synthetic"), ("db_sha256", "0" * 64),
            ("county", "99999"), ("year", "2018"), ("month", "7"), ("day_type", "weekday"),
            ("tool_version", "1"), ("created", "2026-01-01T00:00:00Z"), ("ac_hour_rule", "synthetic"))


def fuel_of(name):
    """The fuel type field of a class name (sourceType_regClass_fuelType_engTech_modelYear)."""
    return int(name.split("_")[2])


def fuel_cells(name, energy, flex_scale):
    """The fuel mass and volume cells for energy (kJ) of the class: electric none, CNG no volume, flex-fuel its own
    per-mode columns (FLEX_*_PER_MODE times flex_scale), any other gasoline-like."""
    fuel = fuel_of(name)
    if fuel == 9:
        return 0.0, "0.0"
    if fuel == 3:
        return energy / CNG_ENERGY_CONTENT, ""
    if fuel == 5:
        return FLEX_GRAMS_PER_MODE * flex_scale, "%r" % (FLEX_ML_PER_MODE * flex_scale)
    return energy / ENERGY_CONTENT, "%r" % (energy / ENERGY_CONTENT / DENSITY * 1000.0)


def write(path, classes=(GASOLINE, ELECTRIC, CNG, FLEX), drop_modes=(), uniform=False, scale=1.0, physics=PHYSICS,
          starts=True, start_scale=1.0, wear=True):
    """Create the data directory at path; drop_modes removes those opModes from every class's rows.
    With uniform every hour maps to condition 0 (no hour-0 special case). Every rate is multiplied by scale, so two
    directories can be told apart by their results. A class's fuel is the field of its name: 9 is electric, 3 CNG
    (no volume), 5 flex-fuel, any other gasoline-like (invented numbers, diesel included). physics replaces the
    road-load coefficients (A, B, C, mass, fixedMassFactor) of every class. Without starts the directory has no
    start tables (starts.csv, soak.csv), as one written before phase 2; start_scale multiplies every start value (0
    gives a directory whose starts add nothing, the control of a run whose starts cannot be switched off). Without
    wear the directory has no wear tables (wear.csv, pm10.csv), as one written before phase 3."""
    os.makedirs(path, exist_ok=True)

    def table(name, lines):
        with open(os.path.join(path, name), "w") as f:
            f.write("\n".join(lines) + "\n")

    table("metadata.csv", ["key,value"] + ["%s,%s" % kv for kv in METADATA] + (["start_tables,1"] if starts else [])
          + (["wear_tables,1"] if wear else []))
    table("conditions.csv", ["hour,condition"] + ["%d,%d" % (h, 0 if h == 0 or uniform else 1) for h in range(24)])
    table("condition_values.csv", ["condition,tempF,rh,pressure_inhg,ac_hour", "0,60.0,50.0,,0", "1,90.0,40.0,,1"])
    table("physics.csv", ["class,A,B,C,mass,fixedMassFactor"] + ["%s,%s" % (c, ",".join(repr(x) for x in physics))
                                                                 for c in classes])
    rows = []
    for c in classes:
        for cond, cond_scale in CONDITION_SCALE.items():
            for m in RUNNING_MODES:
                if m in drop_modes:
                    continue
                co2 = 3.6 * m * cond_scale * scale
                energy = 3600.0 * m * cond_scale * scale
                grams, millilitres = fuel_cells(c, energy, m * cond_scale * scale)
                rows.append("%s,%d,%d,%r,%r,%r,%r,%r,%r,%r,%s" % (
                    c, cond, m, energy, co2, 4 * co2, 2 * co2, 3 * co2, 5 * co2, grams, millilitres))
    table("running.csv", ["class,condition,opMode,energy_kJh,co2_gh,nox_gh,co_gh,thc_gh,pm25_gh,fuel_gh,fuel_mlh"]
          + rows)
    if wear:
        rows = []
        for c in classes:
            for cond, cond_scale in CONDITION_SCALE.items():
                for process, base, modes in (("brake", BRAKE_BASE, BRAKE_MODES), ("tire", TIRE_BASE, TIRE_MODES)):
                    rows += ["%s,%d,%s,%d,%r" % (c, cond, process, m, 3.6 * (base + m) * cond_scale * scale)
                             for m in modes]
        table("wear.csv", ["class,condition,process,opMode,pm25_gh"] + rows)
        table("pm10.csv", ["class,exhaust_running,exhaust_start,brake,tire"]
              + ["%s,%s" % (c, ",".join(repr(x) for x in PM10_RATIOS)) for c in classes])
    if not starts:
        return
    rows = []
    for c in classes:
        for cond, cond_scale in CONDITION_SCALE.items():
            for m in START_MODES:
                factor = m * cond_scale * scale * start_scale
                co2 = factor
                energy = START_ENERGY_PER_MODE * factor
                # the flex-fuel columns per start relate to its running ones as the energy does (10 kJ vs 3600 kJ/h)
                grams, millilitres = fuel_cells(c, energy, factor * START_ENERGY_PER_MODE / 3600.0)
                rows.append("%s,%d,%d,%r,%r,%r,%r,%r,%r,%r,%s" % (
                    c, cond, m, energy, co2, 4 * co2, 2 * co2, 3 * co2, 5 * co2, grams, millilitres))
    table("starts.csv", ["class,condition,opMode,energy_kJ,co2_g,nox_g,co_g,thc_g,pm25_g,fuel_g,fuel_ml"] + rows)
    source_types = sorted({int(c.split("_")[0]) for c in classes})
    table("soak.csv", ["sourceType,hour,opMode,fraction"] + ["%d,%d,%d,%r" % (st, h, m, SOAK_FRACTIONS.get(m, 0.0))
                                                             for st in source_types for h in range(24)
                                                             for m in START_MODES])
