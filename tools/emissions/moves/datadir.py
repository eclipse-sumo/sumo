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

# @file    datadir.py
# @author  Justin Stewart
# @date    2026-11-20

"""
Builds and writes the SUMO MOVES data directory: plain CSV files (header line, ',' separated) that the
C++ helper loads. One physics row per class, one block of per-operating-mode running rates per
(class, condition), one block of per-soak-mode start rates per (class, condition), MOVES's default soak
distribution per source type, one block of brake and tire wear rates per (class, condition), one row of PM10/PM2.5
ratios per class, and one block of hotelling rates per (class, condition) and one hotelling mix per class for the
classes that hotel.

    metadata.csv          key,value
    conditions.csv        hour,condition                      (24 rows, hour 0-23)
    condition_values.csv  condition,tempF,rh,pressure_inhg,ac_hour
    physics.csv           class,A,B,C,mass,fixedMassFactor
    running.csv           class,condition,opMode,energy_kJh,co2_gh,nox_gh,co_gh,thc_gh,pm25_gh,fuel_gh,fuel_mlh
    starts.csv            class,condition,opMode,energy_kJ,co2_g,nox_g,co_g,thc_g,pm25_g,fuel_g,fuel_ml
    soak.csv              sourceType,hour,opMode,fraction
    wear.csv              class,condition,process,opMode,pm25_gh
    pm10.csv              class,exhaust_running,exhaust_start,brake,tire,hotelling_200,hotelling_201,hotelling_203
    hotelling.csv         class,condition,opMode,energy_kJh,co2_gh,nox_gh,co_gh,thc_gh,pm25_gh,fuel_gh,fuel_mlh
    hotelling_mix.csv     class,opMode,fraction

An empty pressure_inhg means the county's default barometric pressure. ac_hour is the 0-based hour of
day (MOVES hourID - 1) whose air-conditioning activity terms the condition's rates were computed with:
the first hour mapped to that condition (the importer refuses weather files whose merged hours differ in
those terms).

fuel_gh is the mass (g/h) and fuel_mlh the volume (ml/h) of fuel burned in the mode. Each burned fuel is
converted with its own fuel-supply market-share weighted energy content (fuelsubtype.energyContent, MJ/kg)
and its own density (fueltype.fuelDensity, g/gal, as g/l), then weighted by the fuel usage fraction:
fuel_gh = sum_i u_i * energy_i / content_i. A flex-fuel class therefore burns mostly gasoline, not E85. They
are 0 for electricity, and fuel_mlh is empty where MOVES has no density (CNG).

starts.csv holds the rates of one engine start per soak operating mode 101-108 (soaked < 6 min, 6-30, 30-60,
60-90, 90-120, 120-360, 360-720 min, 720 min or more): energy in kJ per start, pollutants and fuel mass in g per
start, fuel volume in ml per start (empty where MOVES has no density). A condition's rates use its weather and
the A/C inputs of its ac_hour, as running.csv does. soak.csv is MOVES's default soak distribution (the share of
starts in each opMode by hour of day 0-23, MOVES hourID - 1) for the data directory's day type, for the source
types of the imported classes. Like MOVES it does not depend on the vehicle's age. The fractions of each
(sourceType, hour) sum to 1. metadata.csv's start_tables is 1 when both files are present; a directory without
them has running rates only.

wear.csv holds brake and tire wear PM2.5 in g/h per opMode (process brake or tire): a brake row for every running opMode
and 501 (standing still), 0 where MOVES has no brake rate, and a tire row for every speed band 400-416, for each class
and condition. pm10.csv holds the PM10/PM2.5 ratio of each class for running exhaust, start exhaust (both apply to
pm25_gh / pm25_g of running.csv and starts.csv), brake and tire wear. metadata.csv's wear_tables is 1 when both files
are present; a directory without them has no brake and tire wear.

hotelling.csv holds, for each class that hotels (source type 62 with a MOVES hotelling mix for its fuel and model year;
see hotelling.py) and each condition, the rates per hour spent in hotelling opMode 200 (extended idle), 201 (auxiliary
power unit) and 203 (shore power), in running.csv's units. Shore power's energy is grid electricity: its CO2, fuel_gh
and fuel_mlh are 0. hotelling_mix.csv holds each such class's fractions of a hotelling hour in opModes 200, 201, 203 and
204 (engine off); a class without rows there does not hotel. pm10.csv's hotelling_200/201/203 are the PM10/PM2.5 ratios
of processes 90 and 91 for the classes that hotel and empty for all others. metadata.csv's hotelling_tables is 1 when
hotelling.csv and hotelling_mix.csv are present (header only when no class hotels); a directory without them has no
hotelling.
"""
import csv
import datetime
import hashlib
import math
import os

from . import hotelling, running, start, wear

TOOL_VERSION = "1"
RATE_COLUMNS = ("energy_kJh", "co2_gh", "nox_gh", "co_gh", "thc_gh", "pm25_gh", "fuel_gh", "fuel_mlh")
START_COLUMNS = ("energy_kJ", "co2_g", "nox_g", "co_g", "thc_g", "pm25_g", "fuel_g", "fuel_ml")
MAX_REPORTED_CLASSES = 10
MOVES_VERSIONS = {"movesdb20260729": "MOVES6.0.0", "movesdb20241112": "MOVES5.0.x"}


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def physics_row(db, cls):
    """(A, B, C, mass, fixedMassFactor) of the sourceusetypephysics row covering the class's model year."""
    found = [r for r in db.rows("sourceusetypephysics")
             if r["sourceTypeID"] == cls.sourceType and r["regClassID"] == cls.regClass
             and r["beginModelYearID"] <= cls.modelYear <= r["endModelYearID"]]
    if len(found) > 1:
        raise ValueError("class %s: %d sourceusetypephysics rows cover model year %d (model years %s): the road "
                         "load is ambiguous" % (cls.name(), len(found), cls.modelYear,
                                                " and ".join("%d-%d" % (r["beginModelYearID"], r["endModelYearID"])
                                                             for r in found)))
    for r in found:
        return (r["rollingTermA"], r["rotatingTermB"], r["dragTermC"], r["sourceMass"], r["fixedMassFactor"])
    raise KeyError("no physics row for sourceType %d, regClass %d, model year %d"
                   % (cls.sourceType, cls.regClass, cls.modelYear))


def checked_starts(cls, rates):
    """Start rates of a class, refused when a value is not a finite number or is negative (a start emits)."""
    for op, values in rates.items():
        for k, v in values.items():
            if v is not None and not (math.isfinite(v) and v >= 0.0):
                raise ValueError("start rate %s of opMode %d is %r for class %s" % (k, op, v, cls.name()))
    return rates


def checked_hotelling(cls, rates, mix):
    """Hotelling rates of a class, refused when a value is not a finite number or is negative, or when an opMode the
    mix gives a share of an hour has no energy (a hotelling hour would then be partly missing)."""
    for op, values in rates.items():
        for k, v in values.items():
            if v is not None and not (math.isfinite(v) and v >= 0.0):
                raise ValueError("hotelling rate %s of opMode %d is %r for class %s" % (k, op, v, cls.name()))
    for op in hotelling.MODES:
        if mix[op] > 0 and not rates[op]["energy_kJh"] > 0:
            raise KeyError("class %s: hotelling opMode %d has a share of %r of a hotelling hour but no energy rate"
                           % (cls.name(), op, mix[op]))
    return rates


def compute(db, sc, classes):
    """Everything the data directory holds, or raise ValueError naming every class that cannot be built."""
    failures = {}

    def attempt(cls, what):
        try:
            return what()
        except (KeyError, ValueError, StopIteration, ArithmeticError) as e:
            msg = str(e.args[0]) if e.args and not isinstance(e, StopIteration) else "missing fuel or county rows"
            failures.setdefault(cls.name(), msg if cls.name() in msg else "class %s: %s" % (cls.name(), msg))
            return None

    physics = {c.name(): attempt(c, lambda: physics_row(db, c)) for c in classes}
    try:
        running.warm(db, classes)
    except (KeyError, ValueError):
        for c in classes:   # the prefetch cannot say which class it choked on: ask one at a time
            attempt(c, lambda: running.warm(db, [c]))
    start.warm(db, sc, [c for c in classes if c.name() not in failures])
    wear.warm(db, sc, [c for c in classes if c.name() not in failures])
    hotelling.warm(db, sc, [c for c in classes if c.name() not in failures])
    ac_hour = {}
    for h, cid in enumerate(sc.hourToCondition):
        ac_hour.setdefault(cid, h)
    rates, starts, wears, pm10, hotels, mixes = {}, {}, {}, {}, {}, {}
    for c in classes:
        if c.name() in failures:
            continue
        p = attempt(c, lambda: wear.pm10_ratios(db, c, sc))
        if p is not None:
            pm10[c.name()] = p
        mix = attempt(c, lambda: hotelling.hotelling_mix(db, c, sc))
        if mix is not None:
            mixes[c.name()] = mix
            p = attempt(c, lambda: hotelling.pm10_ratios(db, c, sc))
            if p is not None:
                pm10.setdefault(c.name(), {}).update(p)
        for cond in sc.conditions:
            r = attempt(c, lambda: running.running_rates(db, sc, c, cond, hour=ac_hour[cond.id], with_fuel=True))
            if r is not None:
                rates[(c.name(), cond.id)] = r
            s = attempt(c, lambda: checked_starts(c, start.start_rates(db, sc, c, cond, hour=ac_hour[cond.id])))
            if s is not None:
                starts[(c.name(), cond.id)] = s
            w = attempt(c, lambda: wear.wear_rates(db, sc, c, cond, hour=ac_hour[cond.id]))
            if w is not None:
                wears[(c.name(), cond.id)] = w
            if mix is not None:
                h = attempt(c, lambda: checked_hotelling(
                    c, hotelling.hotelling_rates(db, sc, c, cond, hour=ac_hour[cond.id]), mix))
                if h is not None:
                    hotels[(c.name(), cond.id)] = h
    soak = {}
    for st in sorted({c.sourceType for c in classes}):
        try:
            soak[st] = start.soak_distribution(db, sc, st)
        except (KeyError, ValueError) as e:
            failures.setdefault("source type %d" % st, str(e.args[0]))   # the message names the source type
    if failures:
        items = sorted(failures.items())
        text = "; ".join(msg for _, msg in items[:MAX_REPORTED_CLASSES])
        if len(items) > MAX_REPORTED_CLASSES:
            text += "; and %d more classes failed" % (len(items) - MAX_REPORTED_CLASSES)
        raise ValueError(text)
    return physics, rates, ac_hour, starts, soak, wears, pm10, hotels, mixes


def _num(v):
    return "" if v is None else repr(float(v))


def _rate(v):
    return "" if v is None else repr(v)


def write(out, db, sc, classes, dump_path, moves_version, weather=None):
    """Write the data directory to out (created if needed). Nothing is written when any class fails."""
    physics, rates, ac_hour, starts, soak, wears, pm10, hotels, mixes = compute(db, sc, classes)
    os.makedirs(out, exist_ok=True)

    def table(name, header, rows):
        with open(os.path.join(out, name), "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)

    created = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    table("metadata.csv", ("key", "value"), [
        ("moves_version", moves_version), ("db_name", db.name), ("db_sha256", file_sha256(dump_path)),
        ("county", sc.county), ("year", sc.year), ("month", sc.month),
        ("day_type", "weekday" if sc.dayType == 5 else "weekend"),
        ("start_tables", 1), ("wear_tables", 1), ("hotelling_tables", 1), ("tool_version", TOOL_VERSION),
        ("created", created)]
        + ([("weather", weather)] if weather else [])
        + [("ac_hour_rule", "rates use the first hour mapped to each condition (ac_hour in condition_values.csv)")])
    table("conditions.csv", ("hour", "condition"), list(enumerate(sc.hourToCondition)))
    table("condition_values.csv", ("condition", "tempF", "rh", "pressure_inhg", "ac_hour"),
          [(c.id, _num(c.tempF), _num(c.rh), _num(c.pressure_inhg), ac_hour[c.id]) for c in sc.conditions])
    table("physics.csv", ("class", "A", "B", "C", "mass", "fixedMassFactor"),
          [(c.name(),) + tuple(_num(v) for v in physics[c.name()]) for c in classes])
    table("running.csv", ("class", "condition") + ("opMode",) + RATE_COLUMNS,
          [(c.name(), cond.id, op) + tuple(_rate(rates[(c.name(), cond.id)][op][k]) for k in RATE_COLUMNS)
           for c in classes for cond in sc.conditions for op in sorted(rates[(c.name(), cond.id)])])
    table("starts.csv", ("class", "condition", "opMode") + START_COLUMNS,
          [(c.name(), cond.id, op) + tuple(_rate(starts[(c.name(), cond.id)][op][k]) for k in START_COLUMNS)
           for c in classes for cond in sc.conditions for op in sorted(starts[(c.name(), cond.id)])])
    table("soak.csv", ("sourceType", "hour", "opMode", "fraction"),
          [(st, h, op, _rate(f)) for st in sorted(soak) for h in sorted(soak[st])
           for op, f in sorted(soak[st][h].items())])
    table("wear.csv", ("class", "condition", "process", "opMode", "pm25_gh"),
          [(c.name(), cond.id, process, op, _rate(v)) for c in classes for cond in sc.conditions
           for process in ("brake", "tire") for op, v in sorted(wears[(c.name(), cond.id)][process].items())])
    pm10_columns = tuple(name for name, _ in wear.PM10_PPS + hotelling.PM10_PPS)
    table("pm10.csv", ("class",) + pm10_columns,
          [(c.name(),) + tuple(_rate(pm10[c.name()].get(name)) for name in pm10_columns) for c in classes])
    hotelling_classes = [c for c in classes if c.name() in mixes]
    table("hotelling.csv", ("class", "condition", "opMode") + RATE_COLUMNS,
          [(c.name(), cond.id, op) + tuple(_rate(hotels[(c.name(), cond.id)][op][k]) for k in RATE_COLUMNS)
           for c in hotelling_classes for cond in sc.conditions for op in hotelling.MODES])
    table("hotelling_mix.csv", ("class", "opMode", "fraction"),
          [(c.name(), op, _rate(mixes[c.name()][op])) for c in hotelling_classes for op in hotelling.MIX_MODES])
