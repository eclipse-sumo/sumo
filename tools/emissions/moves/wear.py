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

# @file    wear.py
# @author  Justin Stewart
# @date    2026-12-04

"""
Brake wear (MOVES process 9) and tire wear (process 10) PM2.5 rates of one vehicle class under one weather condition,
and the class's PM10/PM2.5 ratios.

MOVES6 keeps brake PM2.5 (polProcess 11609) in emissionRate by source bin (fuel, engine technology, regClass,
model-year group: electric vehicles have their own bins) for opModes 0, 1, 11, 21, 33 and 501 (standing still), and
tire PM2.5 (11710) for the speed bands 400-416 in the bin of the tire
polProcess's model-year group. Both go through the same base rate
generator and calculator as running exhaust, so whatever the adjustment tables hold for these polProcesses applies, in
running exhaust's order: fleet-average EV factor, fuel-effect ratio, temperature 1 + (T - 75)(A + B (T - 75)) (no NOx
humidity factor), air conditioning, inspection/maintenance blend, emissionRateAdjustment. The MOVES6.0.0 and MOVES5.0.x
default databases hold no such rows, so there the rates are the bin rates. A flex-fuel class mixes the bins of the
fuels it burns by fuelusagefraction, as for exhaust.

PM10 is PM2.5 times pm10emissionratio.PM10PM25Ratio for the source type, the fuel burned and the model-year range:
polProcess 10001 (running exhaust), 10002 (start exhaust), 10609 (brake), 10710 (tire).

    rates = wear_rates(open_dump("movesdb.sql"), scenario, cls, cond)
    rates["brake"][501]        # g/h of brake PM2.5 while standing still
    rates["tire"][416]         # g/h of tire PM2.5 in the top speed band
    pm10_ratios(db, cls)["brake"]
"""
import dataclasses

from . import running

BRAKE, TIRE = 11609, 11710
# every running opMode has a brake rate (0 where MOVES has none) so that the C++ helper never meets a missing row
BRAKE_MODES = running.RUN_MODES + (501,)
_BRAKE_CARRIED = (0, 1, 11, 21, 33, 501)   # modes MOVES has a brake rate in; the others emit no brake wear
TIRE_MODES = tuple(range(400, 417))
_PROCESSES = (("brake", BRAKE, BRAKE_MODES), ("tire", TIRE, TIRE_MODES))
PM10_PPS = (("exhaust_running", 10001), ("exhaust_start", 10002), ("brake", 10609), ("tire", 10710))


def _bins(d, cls):
    """{polProcessID: sourceBinID} of a class that burns exactly its own fuel type."""
    return {pp: running.source_bin_id(cls.fuelType, cls.engTech, cls.regClass, running._short_group(d, pp,
                                                                                                    cls.modelYear)[0])
            for _, pp, _ in _PROCESSES}


def _rates(d, bins):
    """{bin: {(polProcessID, opModeID): emissionrate row}} of the wear polProcesses, reading emissionrate once for all
    bins not yet held (wear rows in emissionratebyage are refused: running._check_by_age)."""
    store = d._rates.setdefault("wear", {})
    want = {b for b in bins if b not in store}
    if want:
        for b in want:
            store[b] = {}
        for r in d.db.rows("emissionrate"):
            if r["sourceBinID"] in want and r["polProcessID"] in (BRAKE, TIRE):
                store[r["sourceBinID"]][(r["polProcessID"], r["opModeID"])] = r
    return store


def _pm10(d):
    """{(polProcessID, sourceTypeID, fuelTypeID): [pm10emissionratio rows]}, read once."""
    if "pm10" not in d._tables:
        index = {}
        for r in d.db.rows("pm10emissionratio"):
            index.setdefault((r["polProcessID"], r["sourceTypeID"], r["fuelTypeID"]), []).append(r)
        d._tables["pm10"] = index
    return d._tables["pm10"]


def warm(db, sc, classes):
    """Read the wear rate and PM10 ratio tables once for several classes (wear_rates would otherwise rescan them per
    class).

    A class whose source bins cannot be determined is skipped here: wear_rates raises for it, naming the class."""
    d = running._data(db)
    bins = set()
    for cls in classes:
        try:
            for fuel, _ in running._fuel_usage(d, sc, cls):
                bins.update(_bins(d, dataclasses.replace(cls, fuelType=fuel)).values())
        except (KeyError, ValueError):
            continue
    _rates(d, bins)
    d.by_age_only()   # no scan after running.warm
    _pm10(d)


def _rates_for_fuel(d, sc, cls, cond, hour):
    """Wear rates for a class that burns exactly its own fuel type."""
    bins = _bins(d, cls)
    running._check_by_age(d, cls, bins)
    store = _rates(d, set(bins.values()))
    ch = running._Chain(d, sc, cls, cond, hour)
    out = {}
    for name, pp, modes in _PROCESSES:
        rows = store[bins[pp]]
        if not any(key[0] == pp for key in rows):
            raise KeyError("no emissionrate rows for polProcess %d, source bin %d (%s)" % (pp, bins[pp], cls.name()))
        base = ch.ev_factor(pp) * ch.fuel_ratio(pp) * ch.temperature_factor(pp)
        im, era = ch.im_fraction(pp), ch.rate_adjustment(pp)
        out[name] = {}
        for op in modes:
            r = rows.get((pp, op))
            if r is None:
                if name == "tire" or op in _BRAKE_CARRIED:   # MOVES has a rate here: a hole is a broken database
                    raise KeyError("no emissionrate row for polProcess %d, opMode %d, source bin %d (%s)"
                                   % (pp, op, bins[pp], cls.name()))
                out[name][op] = 0.0   # no brake wear in this mode, as in MOVES
                continue
            scale = base * (1.0 + ch.acf * (ch.fullac.get((pp, op), 1.0) - 1.0))
            out[name][op] = ((1.0 - im) * r["meanBaseRate"] + im * r["meanBaseRateIM"]) * scale * era
    return out


def wear_rates(db, sc, cls, cond, hour=None):
    """Final brake and tire wear PM2.5 rates (g/h) for one class under one weather condition.

    Returns {"brake": {opMode: g/h} for every running opMode and 501, "tire": {400-416: g/h}}. hour (0-based) only
    selects the hour of the chain's A/C inputs, as for running_rates."""
    if cls.modelYear > sc.year:
        raise ValueError("class %s: model year %d is after the calendar year %d" % (cls.name(), cls.modelYear, sc.year))
    d = running._data(db)
    running._check_fuel_usage_groups(d, sc, cls)
    parts = [(fraction, _rates_for_fuel(d, sc, dataclasses.replace(cls, fuelType=fuel), cond, hour))
             for fuel, fraction in running._fuel_usage(d, sc, cls)]
    return running._mix(parts)


def pm10_ratios(db, cls, sc=None, pps=PM10_PPS):
    """{"exhaust_running", "exhaust_start", "brake", "tire": PM10/PM2.5 ratio} of a class (pps: other (name,
    polProcessID) pairs instead).

    The ratio rows are those of the class's source type and model year and of its fuel; with a scenario, of each fuel
    the class burns there (fuelusagefraction). MOVES applies each burned fuel's ratio to that fuel's part, so the burned
    fuels must share the ratio for one per class to be right. A missing row, more than one matching row or burned fuels
    with different ratios raise ValueError naming the class: there is no fallback ratio."""
    d = running._data(db)
    if sc is not None:
        running._check_fuel_usage_groups(d, sc, cls)
    fuels = [cls.fuelType] if sc is None else [f for f, _ in running._fuel_usage(d, sc, cls)]
    index = _pm10(d)
    out = {}
    for name, pp in pps:
        found = {}
        for fuel in fuels:
            rows = [r for r in index.get((pp, cls.sourceType, fuel), ())
                    if r["minModelYearID"] <= cls.modelYear <= r["maxModelYearID"]]
            if len(rows) != 1:
                raise ValueError("%s pm10emissionratio row for polProcess %d, source type %d, fuel %d, model year %d "
                                 "(%s)" % ("no" if not rows else "more than one", pp, cls.sourceType, fuel,
                                           cls.modelYear, cls.name()))
            found[fuel] = float(rows[0]["PM10PM25Ratio"])   # the dump writes a whole ratio as an integer
        if len(set(found.values())) > 1:
            raise ValueError("the fuels burned by %s have different PM10/PM2.5 ratios for polProcess %d (%s): one "
                             "ratio per class cannot stand for MOVES's ratio per fuel burned"
                             % (cls.name(), pp, ", ".join("fuel %d %r" % kv for kv in sorted(found.items()))))
        out[name] = found[fuels[0]]
    return out
