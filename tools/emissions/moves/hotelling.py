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

# @file    hotelling.py
# @author  Justin Stewart
# @date    2026-12-05

"""
Hotelling rates of one long-haul truck class (source type 62, the only one MOVES hotels) under one weather condition,
per hotelling operating mode, and the class's hotelling mix.

MOVES splits a hotelling hour into extended idle (opMode 200, process 90), a diesel auxiliary power unit (201,
process 91), shore power (203, process 91) and engine off (204, nothing emitted) by the fractions of
hotellingactivitydistribution for the fuel and model-year range. The rates here are per hour spent in one opMode (MOVES
multiplies its base rates by the mode's fraction; these are not), so a hotelling hour emits
sum over 200, 201, 203 of fraction x rate.

MOVES6 keeps the hotelling rates of energy and pollutants alike in emissionRate by source bin (none in
emissionRateByAge). They take running exhaust's base rate generator and calculator (running.py's chain), with what
MOVES's base rate calculator does differently for processes 90 and 91:
  - temperature 1 + (T - 75)(A + B (T - 75)) for every polProcess, PM and electric energy included (the exp() form for
    PM and the electric battery term are processes 1 and 2 only); NOx keeps the diesel form (77 - T) A below 77 F, the
    polynomial for other fuels, and the humidity factor K
  - energy is divided by battery x charging efficiency only where evefficiency has a row (MOVES6 has none for processes
    90 and 91); running exhaust requires the row
  - shore power (203): MOVES reports it as its own process 93 and computes no CO2 from it; its energy is electricity
    from the grid, so CO2, fuel_gh and fuel_mlh are 0 and SUMO books the energy as electricity at the wall
  - a polProcess without a row in an opMode emits nothing there, as in MOVES (diesel shore power has energy only, CNG
    has no APU rows)
The rest is running exhaust's: fuel-effect ratios, EV fleet-average factor, A/C (fullACAdjustment x ACFactor), the
inspection/maintenance blend, emissionRateAdjustment, CO2 from energy and carbon content, PM2.5 = EC + non-EC speciated
with the sulfate fractions of the mode's process. A flex-fuel class mixes the fuels it burns by fuelusagefraction.

The mix is that of the first zone with hotellingactivitydistribution rows, in MOVES's order: the county's zone
(countyID x 10), the state's (stateID x 10000, stateID = countyID // 1000), the national default 990000. A class
whose fuel the zone has no rows for does not hotel (MOVES6: only diesel, CNG and electric do).

    rates = hotelling_rates(open_dump("movesdb.sql"), scenario, cls, cond)
    rates[200]["nox_gh"]          # g/h of NOx per hour of extended idle
    hotelling_mix(db, cls, sc)    # {200: 0.5, 201: 0.25, 203: 0.05, 204: 0.2}, or None
"""
import dataclasses

from . import running, wear

SOURCE_TYPE = 62
MODES = (200, 201, 203)
MIX_MODES = MODES + (204,)
SHORE_POWER = 203
_PROCESS = {200: 90, 201: 91, 203: 91}
NATIONAL_ZONE = 990000
MIX_TOLERANCE = 1e-9   # a mix summing to more than 1 by this much is refused
# pm10.csv columns: MOVES's PM10/PM2.5 ratio of the mode's process (shore power has no PM in MOVES; it takes 91's)
PM10_PPS = (("hotelling_200", 10090), ("hotelling_201", 10091), ("hotelling_203", 10091))
_POLLUTANTS = (91, 1, 2, 3, 112, 118)   # energy, THC, CO, NOx, EC, non-EC
_NONEC_NONSO4 = 120


def _pps(cls):
    """polProcessIDs the class has hotelling rates for: energy only for electric classes."""
    pollutants = (91,) if cls.fuelType == running.ELECTRIC else _POLLUTANTS
    return tuple(p * 100 + process for process in (90, 91) for p in pollutants)


def _bins(d, cls):
    """{polProcessID: sourceBinID} of a class that burns exactly its own fuel type."""
    return {pp: running.source_bin_id(cls.fuelType, cls.engTech, cls.regClass,
                                      running._short_group(d, pp, cls.modelYear)[0]) for pp in _pps(cls)}


def _rates(d, bins):
    """{bin: {(polProcessID, opModeID): emissionrate row}} of the hotelling processes, reading emissionrate once for
    all bins not yet held."""
    store = d._rates.setdefault("hotelling", {})
    want = {b for b in bins if b not in store}
    if want:
        for b in want:
            store[b] = {}
        for r in d.db.rows("emissionrate"):
            if r["sourceBinID"] in want and r["polProcessID"] % 100 in (90, 91):
                store[r["sourceBinID"]][(r["polProcessID"], r["opModeID"])] = r
    return store


def warm(db, sc, classes):
    """Read the hotelling rate and mix tables once for several classes (hotelling_rates would otherwise rescan
    emissionrate per class). Classes of other source types need nothing.

    A class whose source bins cannot be determined is skipped here: hotelling_rates raises for it, naming the class."""
    classes = [c for c in classes if c.sourceType == SOURCE_TYPE]
    if not classes:
        return
    d = running._data(db)
    d.table("hotellingactivitydistribution")
    bins = set()
    for cls in classes:
        try:
            for fuel, _ in running._fuel_usage(d, sc, cls):
                bins.update(_bins(d, dataclasses.replace(cls, fuelType=fuel)).values())
        except (KeyError, ValueError):
            continue
    _rates(d, bins)
    d.by_age_only()   # no scan after running.warm


def _temperature(ch, pp):
    """MOVES's temperature adjustment for processes 90 and 91."""
    if pp // 100 == 3:
        return ch.temperature_factor(pp)   # running's NOx form and humidity factor hold for 90 and 91 too
    a, b = ch.temperature_terms(pp)
    t = ch.cond.tempF
    return 1.0 + (t - 75.0) * (a + (t - 75.0) * b)


def _efficiency(ch, pp):
    """Battery x charging efficiency of an electric class where evefficiency has a row, else 1 (as MOVES)."""
    if ch.cls.fuelType != running.ELECTRIC:
        return 1.0
    try:
        return ch.ev_efficiency(pp)
    except KeyError:   # running exhaust requires the row; MOVES divides only where one exists
        return 1.0


def _rates_for_fuel(d, sc, cls, cond, hour):
    """Hotelling rates for a class that burns exactly its own fuel type (no fuel columns yet)."""
    bins = _bins(d, cls)
    running._check_by_age(d, cls, bins)
    store = _rates(d, set(bins.values()))
    ch = running._Chain(d, sc, cls, cond, hour)

    def final(pp, op):
        r = store[bins[pp]].get((pp, op))
        if r is None:
            return 0.0   # MOVES has no rate here and emits nothing
        im = ch.im_fraction(pp)
        im_rate = r["meanBaseRateIM"] or 0.0   # MOVES6 has NULLs here (diesel 200); its workers read NULL as 0
        scale = (ch.fuel_ratio(pp) * ch.ev_factor(pp) * _temperature(ch, pp)
                 * (1.0 + ch.acf * (ch.fullac.get((pp, op), 1.0) - 1.0)))
        return ((1.0 - im) * r["meanBaseRate"] + im * im_rate) * scale * ch.rate_adjustment(pp) \
            / _efficiency(ch, pp)

    out = {}
    for op in MODES:
        process = _PROCESS[op]
        energy = final(9100 + process, op)
        out[op] = {"energy_kJh": energy, "co2_gh": 0.0, "nox_gh": 0.0, "co_gh": 0.0, "thc_gh": 0.0, "pm25_gh": 0.0}
        if cls.fuelType == running.ELECTRIC:
            continue
        nonec = final(11800 + process, op)
        pm25 = final(11200 + process, op)
        if nonec:
            so4, h2o, other = ch.sulfate_split(process)
            pm25 += nonec * (other * ch.fuel_ratio(_NONEC_NONSO4 * 100 + process) + so4 + h2o)
        out[op].update({
            "co2_gh": 0.0 if op == SHORE_POWER else energy * ch.co2_per_kj,
            "nox_gh": final(300 + process, op),
            "co_gh": final(200 + process, op),
            "thc_gh": final(100 + process, op),
            "pm25_gh": pm25,
        })
    return out


def hotelling_rates(db, sc, cls, cond, hour=None):
    """Final hotelling rates per opMode 200, 201, 203 for one source-type-62 class under one weather condition.

    Returns {opMode: {"energy_kJh", "co2_gh", "nox_gh", "co_gh", "thc_gh", "pm25_gh", "fuel_gh", "fuel_mlh"}} per hour
    in that opMode, running.csv's quantities: fuel mass and volume from each burned fuel's energy content and density
    (fuel_mlh None without a density), 0 for electricity and for shore power. hour (0-based) selects the hour of the
    chain's A/C inputs, as for running_rates."""
    if cls.sourceType != SOURCE_TYPE:
        raise ValueError("class %s: MOVES applies hotelling to source type %d only" % (cls.name(), SOURCE_TYPE))
    if cls.modelYear > sc.year:
        raise ValueError("class %s: model year %d is after the calendar year %d" % (cls.name(), cls.modelYear, sc.year))
    d = running._data(db)
    running._check_fuel_usage_groups(d, sc, cls)
    parts = []
    for fuel, fraction in running._fuel_usage(d, sc, cls):
        part = _rates_for_fuel(d, sc, dataclasses.replace(cls, fuelType=fuel), cond, hour)
        shore = part.pop(SHORE_POWER)
        shore["fuel_gh"] = shore["fuel_mlh"] = 0.0   # grid electricity: no fuel burns
        part = running._with_fuel(db, sc, fuel, part)
        part[SHORE_POWER] = shore
        parts.append((fraction, part))
    return running._mix(parts)


def hotelling_mix(db, cls, sc=None):
    """{opMode 200, 201, 203, 204: fraction of a hotelling hour} of a class, or None when it does not hotel.

    A class hotels when its source type is 62 and the zone MOVES picks for the scenario's county has
    hotellingactivitydistribution rows for its fuel; without a scenario the national zone is used. Rows for the fuel
    but none for the model year raise ValueError naming the class (a broken table, not "no hotelling"), as do two rows
    for one opMode, as does a sum over 1 (1e-9 tolerated). An opMode without a row has the fraction 0."""
    if cls.sourceType != SOURCE_TYPE:
        return None
    rows = running._data(db).table("hotellingactivitydistribution")
    zone = NATIONAL_ZONE
    if sc is not None:
        zones = {r["zoneID"] for r in rows}
        zone = next((z for z in (sc.county * 10, sc.county // 1000 * 10000) if z in zones), NATIONAL_ZONE)
    fuel_rows = [r for r in rows if r["zoneID"] == zone and r["fuelTypeID"] == cls.fuelType]
    if not fuel_rows:
        return None
    out = dict.fromkeys(MIX_MODES, 0.0)
    seen = set()
    for r in fuel_rows:
        if not r["beginModelYearID"] <= cls.modelYear <= r["endModelYearID"]:
            continue
        op = r["opModeID"]
        if op in seen or op not in out:
            raise ValueError("class %s: hotellingactivitydistribution has %s opMode %d for zone %d, fuel %d, "
                             "model year %d" % (cls.name(), "a second row for" if op in seen else "the unknown", op,
                                                zone, cls.fuelType, cls.modelYear))
        seen.add(op)
        out[op] = float(r["opModeFraction"])
    if not seen:
        raise ValueError("class %s: hotellingactivitydistribution has rows for fuel %d in zone %d but none for model "
                         "year %d" % (cls.name(), cls.fuelType, zone, cls.modelYear))
    total = sum(out.values())
    if total > 1.0 + MIX_TOLERANCE:   # 204 (engine off) makes up what the others leave, so only an excess is wrong
        raise ValueError("class %s: hotellingactivitydistribution fractions for zone %d, fuel %d, model year %d sum to "
                         "%s, over 1" % (cls.name(), zone, cls.fuelType, cls.modelYear, repr(total)))
    return out


def pm10_ratios(db, cls, sc=None):
    """{"hotelling_200", "hotelling_201", "hotelling_203": PM10/PM2.5 ratio} of a class, by wear.pm10_ratios's rules
    (a missing row raises ValueError naming the class)."""
    return wear.pm10_ratios(db, cls, sc, pps=PM10_PPS)
