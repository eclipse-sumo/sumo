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

# @file    start.py
# @author  Justin Stewart
# @date    2026-12-02

"""
Start-exhaust rate chain (MOVES process 2): per-start rates for the soak operating modes 101-108 of one vehicle
class under one weather condition, and MOVES's default soak distribution (startsOpModeDistribution).

MOVES6 builds a start rate in this order (the shared steps come from running.py):

  1. bin rate (emissionRate for energy 9102, emissionRateByAge for THC, CO, NOx, EC and non-EC PM)
  2. ICE fleet-average EV factor (MOVES applies it in its base rate generator, so before step 3)
  3. start temperature adjustment of the opMode (starttempadjustment): an increment added to THC, CO and NOx
     (LOG or POLY in min(T, 75) - 75), a factor on EC and non-EC PM (B exp(A (72 - min(T, 72))) + C)
  4. fuel-effect ratios
  5. temperature adjustment: 1 + (T - 75)(A + B (T - 75)) for energy and gases, not clamped at 75 F; exp() below
     72 F for PM. No NOx humidity factor and no A/C for starts.
  6. inspection/maintenance blend, then emissionRateAdjustment
  7. flex-fuel usage mix, CO2 from energy and carbon content, PM speciation with the start sulfate fractions

Electric classes have no start energy in MOVES and zero start pollutant rates: all values are 0.
The chain reuses running.py's setup, so it needs the A/C input tables for its hour although starts have no A/C.

    rates = start_rates(open_dump("movesdb.sql"), scenario, cls, cond)
    rates[108]["co2_g"]                       # g per start after a soak of 12 h or more
    soak_distribution(db, scenario, 21)[16]    # {opMode: fraction} of starts in hour 16 (MOVES hourID 17)
"""
import dataclasses
import math

from . import running

START_MODES = tuple(range(101, 109))
# polProcessIDs (pollutant * 100 + process 2)
ENERGY, THC, CO, NOX, EC, NONEC = 9102, 102, 202, 302, 11202, 11802
_PPS = (ENERGY, THC, CO, NOX, EC, NONEC)
_NONEC_NONSO4_FUEL_PP = 12002
_START = 2
_KEYS = ("energy_kJ", "co2_g", "nox_g", "co_g", "thc_g", "pm25_g")


def _start_adjust(row, pp, rate, tempF):
    """Step 3 on one base rate (the opMode's whole weight is 1 for a per-opMode rate)."""
    a, b, c = (row["tempAdjustTermA"] or 0.0), (row["tempAdjustTermB"] or 0.0), (row["tempAdjustTermC"] or 0.0)
    if pp in (EC, NONEC):
        return rate * b * math.exp(a * (72.0 - min(tempF, 72.0))) + c
    x = min(tempF, 75.0) - 75.0
    if row["startTempEquationType"] == "LOG":
        return rate + b * math.exp(a * x) + c
    return rate + x * (a + x * (b + x * c))


def _temperature(ch, pp):
    """Step 5: MOVES's general temperature adjustment for process 2."""
    a, b = ch.temperature_terms(pp)
    t = ch.cond.tempF
    if pp in (EC, NONEC):
        return math.exp(a * (72.0 - t)) if t <= 72.0 else 1.0
    return 1.0 + (t - 75.0) * (a + (t - 75.0) * b)


def _bins(d, cls):
    """({pp: (short model-year group, pollutantprocessmodelyear row)}, {pp: sourceBinID}) of a class that burns
    exactly its own fuel type."""
    groups = {pp: running._short_group(d, pp, cls.modelYear) for pp in _PPS}
    return groups, {pp: running.source_bin_id(cls.fuelType, cls.engTech, cls.regClass, short)
                    for pp, (short, _) in groups.items()}


def warm(db, sc, classes):
    """Read the start rate tables once for several classes (start_rates would otherwise rescan them per class).

    A class whose source bins cannot be determined is skipped here: start_rates raises for it, naming the class."""
    d = running._data(db)
    bins = set()
    for cls in classes:
        try:
            for fuel, _ in running._fuel_usage(d, sc, cls):
                if fuel != running.ELECTRIC:
                    bins.update(_bins(d, dataclasses.replace(cls, fuelType=fuel))[1].values())
        except (KeyError, ValueError):
            continue
    d.bin_rates(bins, process=_START, modes=START_MODES)


def _rates_for_fuel(db, sc, cls, cond, hour):
    """Start rates for a class that burns exactly its own fuel type."""
    if cls.fuelType == running.ELECTRIC:
        if cls.engTech != 30:
            raise ValueError("fuel-cell classes are not validated against MOVES (class %s)" % cls.name())
        return {op: dict.fromkeys(_KEYS, 0.0) for op in START_MODES}
    d = running._data(db)
    ch = running._Chain(d, sc, cls, cond, hour)
    groups, bins = _bins(d, cls)
    store = d.bin_rates(set(bins.values()), process=_START, modes=START_MODES)
    terms = {}
    for r in d.table("starttempadjustment"):
        if r["fuelTypeID"] == cls.fuelType and r["polProcessID"] in groups \
                and r["modelYearGroupID"] == groups[r["polProcessID"]][1]["modelYearGroupID"]:
            terms[(r["polProcessID"], r["opModeID"])] = r
    factors = {pp: (ch.ev_factor(pp), ch.fuel_ratio(pp) * _temperature(ch, pp), ch.im_fraction(pp),
                    ch.rate_adjustment(pp)) for pp in _PPS}

    def row(pp, op):
        if pp == ENERGY:
            table, key, what = "emissionrate", (pp, op), ""
        else:
            table, key, what = "emissionratebyage", (pp, op, ch.age_group), ", age group %d" % ch.age_group
        try:
            return store[(table, _START)][bins[pp]][key]
        except KeyError:
            raise KeyError("no %s row for polProcess %d, opMode %d%s, source bin %d (%s)"
                           % (table, pp, op, what, bins[pp], cls.name())) from None

    def final(pp, op):
        r = row(pp, op)
        ev, scale, im, era = factors[pp]
        sta = terms.get((pp, op))

        def one(rate):
            rate *= ev
            if sta is not None:
                rate = _start_adjust(sta, pp, rate, cond.tempF)
            return rate * scale
        return ((1.0 - im) * one(r["meanBaseRate"]) + im * one(r["meanBaseRateIM"])) * era

    so4_share, h2o_share, other_share = ch.sulfate_split(_START)
    other_fuel = ch.fuel_ratio(_NONEC_NONSO4_FUEL_PP)
    out = {}
    for op in START_MODES:
        energy = final(ENERGY, op)
        nonec = final(NONEC, op)
        out[op] = {
            "energy_kJ": energy,
            "co2_g": energy * ch.co2_per_kj,
            "nox_g": final(NOX, op),
            "co_g": final(CO, op),
            "thc_g": final(THC, op),
            "pm25_g": final(EC, op) + nonec * (other_share * other_fuel + so4_share + h2o_share),
        }
    return out


def start_rates(db, sc, cls, cond, hour=None):
    """Final start-exhaust rates per soak operating mode 101-108 for one class under one weather condition.

    Returns {opMode: {"energy_kJ", "co2_g", "nox_g", "co_g", "thc_g", "pm25_g", "fuel_g", "fuel_ml"}} per start;
    fuel_ml is None for a fuel without a density (CNG). hour (0-based) only selects the hour of the chain's
    shared inputs, as for running_rates; starts have no A/C term. A flex-fuel class mixes the starts of the fuels
    it burns by fuelusagefraction, as running_rates does."""
    if cls.modelYear > sc.year:
        raise ValueError("class %s: model year %d is after the calendar year %d" % (cls.name(), cls.modelYear, sc.year))
    d = running._data(db)
    running._check_fuel_usage_groups(d, sc, cls)
    parts = []
    for fuel, fraction in running._fuel_usage(d, sc, cls):
        part = _rates_for_fuel(db, sc, dataclasses.replace(cls, fuelType=fuel), cond, hour)
        parts.append((fraction, running._with_fuel(db, sc, fuel, part, keys=("energy_kJ", "fuel_g", "fuel_ml"))))
    return running._mix(parts)


def soak_distribution(db, sc, source_type):
    """MOVES's default soak distribution {hour 0-23: {opMode 101-108: fraction}} for the scenario's day type and a
    source type.

    Outside project scale MOVES copies startsOpModeDistribution into its rates operating-mode distribution without
    the ageID column (insert-ignore), so for each hour and opMode the first age row in key order wins: the lowest
    ageID present (ageID 0 in the default database). The same rule is applied here, so the distribution does not
    depend on the vehicle's age. The fractions of each hour must sum to 1."""
    first = {(h, op): v for (st, h, op), v in _first_age_rows(running._data(db), sc.dayType).items()
             if st == source_type}   # (hour, opMode) -> (ageID, fraction) of the lowest ageID
    out = {h: dict.fromkeys(START_MODES, 0.0) for h in range(24)}
    for (h, op), (_, fraction) in first.items():
        out[h][op] = fraction
    missing = sorted(set(range(24)) - {h for h, _ in first})
    if missing:
        raise KeyError("startsopmodedistribution has no rows for day %d, source type %d, hours %s"
                       % (sc.dayType, source_type, missing))
    for h, fractions in out.items():
        if abs(sum(fractions.values()) - 1.0) > 1e-6:
            raise ValueError("startsopmodedistribution for day %d, source type %d, hour %d sums to %.6f, not 1"
                             % (sc.dayType, source_type, h, sum(fractions.values())))
    return out


def _first_age_rows(d, day):
    """{(sourceType, hour 0-23, opMode): (ageID, fraction)} of the lowest ageID in startsopmodedistribution for a
    day type, for every source type in one scan of the table."""
    key = ("soak", day)
    if key not in d._tables:
        first = {}
        for r in d.db.rows("startsopmodedistribution"):
            if r["dayID"] == day and r["opModeID"] in START_MODES:
                k = (r["sourceTypeID"], r["hourID"] - 1, r["opModeID"])
                if k not in first or r["ageID"] < first[k][0]:
                    first[k] = (r["ageID"], r["opModeFraction"])
        d._tables[key] = first
    return d._tables[key]
