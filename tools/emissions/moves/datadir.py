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
C++ helper loads. One physics row per class, and one block of per-operating-mode running rates per
(class, condition).

    metadata.csv          key,value
    conditions.csv        hour,condition                      (24 rows, hour 0-23)
    condition_values.csv  condition,tempF,rh,pressure_inhg,ac_hour
    physics.csv           class,A,B,C,mass,fixedMassFactor
    running.csv           class,condition,opMode,energy_kJh,co2_gh,nox_gh,co_gh,thc_gh,pm25_gh,fuel_gh,fuel_mlh

An empty pressure_inhg means the county's default barometric pressure. ac_hour is the 0-based hour of
day (MOVES hourID - 1) whose air-conditioning activity terms the condition's rates were computed with:
the first hour mapped to that condition (the importer refuses weather files whose merged hours differ in
those terms).

fuel_gh is the mass (g/h) and fuel_mlh the volume (ml/h) of fuel burned in the mode. Each burned fuel is
converted with its own fuel-supply market-share weighted energy content (fuelsubtype.energyContent, MJ/kg)
and its own density (fueltype.fuelDensity, g/gal, as g/l), then weighted by the fuel usage fraction:
fuel_gh = sum_i u_i * energy_i / content_i. A flex-fuel class therefore burns mostly gasoline, not E85. They
are 0 for electricity, and fuel_mlh is empty where MOVES has no density (CNG).
"""
import csv
import datetime
import hashlib
import os

from . import running

TOOL_VERSION = "1"
RATE_COLUMNS = ("energy_kJh", "co2_gh", "nox_gh", "co_gh", "thc_gh", "pm25_gh", "fuel_gh", "fuel_mlh")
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
    for r in db.rows("sourceusetypephysics"):
        if (r["sourceTypeID"] == cls.sourceType and r["regClassID"] == cls.regClass
                and r["beginModelYearID"] <= cls.modelYear <= r["endModelYearID"]):
            return (r["rollingTermA"], r["rotatingTermB"], r["dragTermC"], r["sourceMass"], r["fixedMassFactor"])
    raise KeyError("no physics row for sourceType %d, regClass %d, model year %d"
                   % (cls.sourceType, cls.regClass, cls.modelYear))


def compute(db, sc, classes):
    """Everything the data directory holds, or raise ValueError naming every class that cannot be built."""
    failures = {}

    def attempt(cls, what):
        try:
            return what()
        except (KeyError, ValueError, StopIteration) as e:
            failures.setdefault(cls.name(), str(e.args[0]) if e.args and not isinstance(e, StopIteration)
                                else "missing fuel or county rows")
            return None

    physics = {c.name(): attempt(c, lambda: physics_row(db, c)) for c in classes}
    try:
        running.warm(db, classes)
    except (KeyError, ValueError):
        for c in classes:   # the prefetch cannot say which class it choked on: ask one at a time
            attempt(c, lambda: running.warm(db, [c]))
    ac_hour = {}
    for h, cid in enumerate(sc.hourToCondition):
        ac_hour.setdefault(cid, h)
    rates = {}
    for c in classes:
        if c.name() in failures:
            continue
        for cond in sc.conditions:
            r = attempt(c, lambda: running.running_rates(db, sc, c, cond, hour=ac_hour[cond.id], with_fuel=True))
            if r is not None:
                rates[(c.name(), cond.id)] = r
    if failures:
        items = sorted(failures.items())
        text = "; ".join("class %s: %s" % kv for kv in items[:MAX_REPORTED_CLASSES])
        if len(items) > MAX_REPORTED_CLASSES:
            text += "; and %d more classes failed" % (len(items) - MAX_REPORTED_CLASSES)
        raise ValueError(text)
    return physics, rates, ac_hour


def _num(v):
    return "" if v is None else repr(float(v))


def _rate(v):
    return "" if v is None else repr(v)


def write(out, db, sc, classes, dump_path, moves_version):
    """Write the data directory to out (created if needed). Nothing is written when any class fails."""
    physics, rates, ac_hour = compute(db, sc, classes)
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
        ("tool_version", TOOL_VERSION), ("created", created),
        ("ac_hour_rule", "rates use the first hour mapped to each condition (ac_hour in condition_values.csv)")])
    table("conditions.csv", ("hour", "condition"), list(enumerate(sc.hourToCondition)))
    table("condition_values.csv", ("condition", "tempF", "rh", "pressure_inhg", "ac_hour"),
          [(c.id, _num(c.tempF), _num(c.rh), _num(c.pressure_inhg), ac_hour[c.id]) for c in sc.conditions])
    table("physics.csv", ("class", "A", "B", "C", "mass", "fixedMassFactor"),
          [(c.name(),) + tuple(_num(v) for v in physics[c.name()]) for c in classes])
    table("running.csv", ("class", "condition") + ("opMode",) + RATE_COLUMNS,
          [(c.name(), cond.id, op) + tuple(_rate(rates[(c.name(), cond.id)][op][k]) for k in RATE_COLUMNS)
           for c in classes for cond in sc.conditions for op in sorted(rates[(c.name(), cond.id)])])
