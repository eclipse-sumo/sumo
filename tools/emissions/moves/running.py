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

# @file    running.py
# @author  Justin Stewart
# @date    2026-11-20

"""
Running-exhaust rate chain: turns a MOVES default database into final
per-operating-mode rates for one vehicle class under one weather condition,
in the order MOVES6 applies its adjustments:

  1. bin rate (emissionRate for energy, emissionRateByAge for pollutants/PM)
  2. fuel-effect ratios from the county fuel supply
  3. temperature adjustment and the NOx humidity factor K
  4. air conditioning (fullACAdjustment x ACFactor)
  5. inspection/maintenance blend
  6. EV fleet-average factor (THC and NOx for light duty; whatever fleetavgadjustment lists)
  7. emissionRateAdjustment
  8. market-share weighting over fuel formulations
  9. CO2 and PM speciation

Fuels 1 (gasoline), 2 (diesel), 3 (CNG) and 5 (E85) take the whole chain. Electric classes (fuel 9)
carry running energy only: bin rate, the EV temperature term, A/C, emissionRateAdjustment, then division
by battery x charging efficiency (energy at the wall); CO2 and all exhaust pollutants are 0.

Scope: running exhaust only (polProcessIDs ending in 01; start exhaust is start.py, brake and tire wear wear.py). Not
supported: crankcase processes, the pseudo-THC pollutant 10001 that MOVES derives for E85, extended idle,
and fuel-cell electric classes (engTech 40). Only electric engTech 30 is validated against MOVES.

    rates = running_rates(open_dump("movesdb.sql"), scenario, cls, cond, hour=16)
    rates[21]["nox_gh"]   # g/h in operating mode 21
"""
import dataclasses
import math
import weakref

from .fuelexpr import evaluate

RUN_MODES = (0, 1, 11, 12, 13, 14, 15, 16, 21, 22, 23, 24, 25, 27, 28, 29, 30, 33, 35, 37, 38, 39, 40)
# polProcessIDs (pollutant * 100 + process 1) the chain reads rates for
ENERGY, THC, CO, NOX, EC, NONEC = 9101, 101, 201, 301, 11201, 11801
_AGE_RATE_PPS = (THC, CO, NOX, EC, NONEC)
_NONEC_NONSO4_FUEL_PP = 12001   # fuel effects on the part of non-EC PM that is neither sulfate nor water
_FUEL_PROPS = ("RVP", "sulfurLevel", "ETOHVolume", "MTBEVolume", "ETBEVolume", "TAMEVolume", "aromaticContent",
               "olefinContent", "benzeneContent", "e200", "e300", "PAHContent", "BioDieselEsterVolume", "T50", "T90")
ELECTRIC = 9
_HIGH_ETHANOL_SUBTYPES = (51, 52)   # E70, E85
_E10_OVERRIDES = ("sulfurLevel", "ETOHVolume", "MTBEVolume", "ETBEVolume", "TAMEVolume", "aromaticContent",
                  "olefinContent", "benzeneContent", "e200", "e300", "BioDieselEsterVolume", "CetaneIndex",
                  "PAHContent", "T50", "T90")
_CO2_PER_C = 44.0 / 12.0
_INHG_TO_KPA = 3.38639
LITRES_PER_GALLON = 3.785411784


def source_bin_id(fuelType, engTech, regClass, shortModelYearGroup):
    """sourceBinID: 1, fuel(2), engTech(2), regClass(2), short model-year group(2), ten zeros."""
    return int("1%02d%02d%02d%02d" % (fuelType, engTech, regClass, shortModelYearGroup) + "0" * 10)


def _age_range(group_id):
    return (0, group_id) if group_id < 100 else (group_id // 100, group_id % 100)


def _meteorology(tempF, rh, pressure_inhg):
    """Heat index (F), specific humidity (g/kg dry air) and water mole fraction."""
    if tempF < 78:
        hi = tempF
    else:
        hi = min(-42.379 + 2.04901523 * tempF + 10.14333127 * rh - 0.22475541 * tempF * rh
                 - 0.00683783 * tempF * tempF - 0.05481717 * rh * rh + 0.00122874 * tempF * tempF * rh
                 + 0.00085282 * tempF * rh * rh - 0.00000199 * tempF * tempF * rh * rh, 120)
    tk = (5.0 / 9.0) * (tempF - 32.0) + 273.15
    ph2o = 10 ** (10.79574 * (1 - 273.15 / tk) - 5.028 * math.log10(tk / 273.15)
                  + 1.50475e-4 * (1 - 10 ** (-8.2969 * (tk / 273.15 - 1)))
                  + 0.42873e-3 * (10 ** (4.76955 * (1 - 273.15 / tk)) - 1) - 0.2138602)
    pb = pressure_inhg * _INHG_TO_KPA
    pv = rh / 100.0 * ph2o
    return hi, 621.1 * pv / (pb - pv), pv / pb


def _emissionrate_only(pp):
    """Whether a polProcess's rates are read from emissionrate alone (brake and tire wear, hotelling processes 90 and
    91): rows of it in emissionratebyage would be ignored, so they are refused (_check_by_age)."""
    return pp in (11609, 11710) or pp % 100 in (90, 91)


class _Data:
    """Per-dump cache. Tables are re-scanned on every Dump.rows call, so small ones are
    read once and the large rate tables are filtered to the source bins asked for."""

    def __init__(self, db):
        self.db = db
        self._tables = {}
        self._rates = {}
        self._ev = {}

    def table(self, name):
        if name not in self._tables:
            self._tables[name] = list(self.db.rows(name))
        return self._tables[name]

    def select(self, name, key, pred):
        """Rows of a large table satisfying pred, remembered under key (the full table is never held)."""
        if (name, key) not in self._tables:
            self._tables[(name, key)] = [r for r in self.db.rows(name) if pred(r)]
        return self._tables[(name, key)]

    def table_index(self, name, column):
        key = (name, column)
        if key not in self._tables:
            self._tables[key] = {r[column]: r for r in self.table(name)}
        return self._tables[key]

    def ppmy(self):
        """Running-, start-, brake-, tire- and hotelling-process rows of pollutantprocessmodelyear keyed
        (polProcessID, modelYearID)."""
        if "ppmy" not in self._tables:
            self._tables["ppmy"] = {(r["polProcessID"], r["modelYearID"]): r
                                    for r in self.db.rows("pollutantprocessmodelyear")
                                    if r["polProcessID"] % 100 in (1, 2, 9, 10, 90, 91)}
        return self._tables["ppmy"]

    def bin_rates(self, bins, process=1, modes=RUN_MODES):
        """{bin: {(polProcessID, opModeID): row}} for energy; ageGroupID joins the key for the by-age table.

        The stores are named by table for running exhaust and (table, process) for another process."""
        for table in ("emissionrate", "emissionratebyage"):
            store = self._rates.setdefault(table if process == 1 else (table, process), {})
            want = {b for b in bins if b not in store}
            if not want:
                continue
            for b in want:
                store[b] = {}
            # the first scan of emissionratebyage also collects what by_age_only needs (no scan of its own)
            by_age = set() if table == "emissionratebyage" and "by_age_only" not in self._tables else None
            for r in self.db.rows(table):
                if r["sourceBinID"] in want and r["polProcessID"] % 100 == process and r["opModeID"] in modes:
                    key = (r["polProcessID"], r["opModeID"], r["ageGroupID"]) if "ageGroupID" in r else (
                        r["polProcessID"], r["opModeID"])
                    store[r["sourceBinID"]][key] = r
                if by_age is not None and _emissionrate_only(r["polProcessID"]):
                    by_age.add((r["sourceBinID"], r["polProcessID"]))
            if by_age is not None:
                self._tables["by_age_only"] = by_age
        return self._rates

    def by_age_only(self):
        """{(sourceBinID, polProcessID)} of the emissionratebyage rows of the emissionrate-only polProcesses."""
        if "by_age_only" not in self._tables:
            self._tables["by_age_only"] = {(r["sourceBinID"], r["polProcessID"])
                                           for r in self.db.rows("emissionratebyage")
                                           if _emissionrate_only(r["polProcessID"])}
        return self._tables["by_age_only"]

    def ev_fraction(self, my, group):
        """National share of age-0 EV sales for a fleet-average group (None when there is no sales data)."""
        key = (my, group)
        if key not in self._ev:
            groups = {r["regClassID"]: r["fleetAvgGroupID"] for r in self.table("regulatoryclass")}
            pop = {r["sourceTypeID"]: r["sourceTypePopulation"] for r in self.table("sourcetypeyear")
                   if r["yearID"] == my}
            age0 = {r["sourceTypeID"]: r["ageFraction"] for r in self.table("sourcetypeagedistribution")
                    if r["yearID"] == my and r["ageID"] == 0}
            ev = total = 0.0
            for r in self.table("samplevehiclepopulation"):
                st = r["sourceTypeID"]
                if r["modelYearID"] != my or groups.get(r["regClassID"]) != group or st not in pop or st not in age0:
                    continue
                w = pop[st] * age0[st] * r["stmyFraction"]
                total += w
                if r["fuelTypeID"] == 9:
                    ev += w
            self._ev[key] = ev / total if total > 0 else None
        return self._ev[key]


_CACHE = weakref.WeakKeyDictionary()


def _data(db):
    if db not in _CACHE:
        _CACHE[db] = _Data(db)
    return _CACHE[db]


def _short_group(d, pp, my):
    """(short model-year group, pollutantprocessmodelyear row) for a polProcess and model year."""
    r = d.ppmy().get((pp, my))
    if r is None:
        raise KeyError("no model-year group for polProcess %d, model year %d" % (pp, my))
    return d.table_index("modelyeargroup", "modelYearGroupID")[r["modelYearGroupID"]]["shortModYrGroupID"], r


def _rate_pps(cls):
    return (ENERGY,) if cls.fuelType == ELECTRIC else (ENERGY,) + _AGE_RATE_PPS


def _bins_for(d, cls):
    return {pp: source_bin_id(cls.fuelType, cls.engTech, cls.regClass, _short_group(d, pp, cls.modelYear)[0])
            for pp in _rate_pps(cls)}


def warm(db, classes):
    """Read the rate tables once for several classes (running_rates would otherwise rescan per class)."""
    d = _data(db)
    d.bin_rates({b for cls in classes for b in _bins_for(d, cls).values()})


def _check_by_age(d, cls, bins):
    """Refuse a class with emissionratebyage rows for a polProcess its rates are read from emissionrate for (bins:
    {polProcessID: sourceBinID} of wear or hotelling). The default databases have none, and the wear and hotelling
    chains do not read that table: such rows would be ignored without a word."""
    found = d.by_age_only()
    for pp, b in sorted(bins.items()):
        if (b, pp) in found:
            raise ValueError("class %s: emissionratebyage has rows for polProcess %d (source bin %d), which the import "
                             "reads from emissionrate only" % (cls.name(), pp, b))


def _one(rows, what):
    if not rows:
        raise KeyError(what)
    return rows[0]


class _Chain:
    def __init__(self, d, sc, cls, cond, hour):
        self.d, self.sc, self.cls, self.cond = d, sc, cls, cond
        self.age = sc.year - cls.modelYear
        county = _one([r for r in d.table("county") if r["countyID"] == sc.county], "unknown county %d" % sc.county)
        self.gpa = county["GPAFract"]
        pressure = cond.pressure_inhg if cond.pressure_inhg is not None else county["barometricPressure"]
        self.hi, self.sh, self.xh2o = _meteorology(cond.tempF, cond.rh, pressure)
        self._fuel_supply(sc)
        self._air_conditioning(sc, hour)
        self.k = self._nox_k()
        self.age_group = self._age_group()

    # -- inputs ---------------------------------------------------------
    def _fuel_supply(self, sc):
        d, cls = self.d, self.cls
        self.supply, self.expressions, self.co2_per_kj = [], {}, 0.0
        if cls.fuelType == ELECTRIC:
            return   # no liquid fuel: no fuel effects, no carbon
        fuel_year = _one([r["fuelYearID"] for r in d.table("year") if r["yearID"] == sc.year], "unknown year")
        month_group = _one([r["monthGroupID"] for r in d.table("monthofanyyear") if r["monthID"] == sc.month],
                           "unknown month")
        region = _one([r["regionID"] for r in d.select("regioncounty", sc.county, lambda r: r["countyID"] == sc.county)
                       if r["fuelYearID"] == fuel_year and r["regionCodeID"] == 1], "no fuel region for county")
        formulations = {r["fuelFormulationID"]: r for r in d.table("fuelformulation")}
        subtypes = {r["fuelSubtypeID"]: r for r in d.table("fuelsubtype")}
        # (formulation row, subtype row, props for expressions, share)
        wanted = (region, fuel_year, month_group)
        e10 = {r["fuelRegionID"]: r for r in d.table("e10fuelproperties")
               if r["fuelYearID"] == fuel_year and r["monthGroupID"] == month_group
               and r["fuelRegionID"] in (0, region)}
        shares = 0.0
        for r in d.select("fuelsupply", wanted,
                          lambda r: (r["fuelRegionID"], r["fuelYearID"], r["monthGroupID"]) == wanted):
            f = self._high_ethanol_as_e10(formulations[r["fuelFormulationID"]], e10, region)
            if subtypes[f["fuelSubtypeID"]]["fuelTypeID"] == cls.fuelType:
                shares += r["marketShare"]
            if subtypes[f["fuelSubtypeID"]]["fuelTypeID"] == cls.fuelType and r["marketShare"] != 0:
                props = {p: float(f[p] or 0.0) for p in _FUEL_PROPS}
                props["bioDieselEsterVolume"] = props["BioDieselEsterVolume"]
                self.supply.append((f, subtypes[f["fuelSubtypeID"]], props, r["marketShare"]))
        if not self.supply:
            raise KeyError("no fuel supply for fuel type %d in region %d" % (cls.fuelType, region))
        _check_market_shares(shares, cls.fuelType, wanted)
        # step 9: g CO2 per kJ
        self.co2_per_kj = sum(ms * st["carbonContent"] * st["oxidationFraction"]
                              for _, st, _, ms in self.supply) * _CO2_PER_C
        for r in d.table("generalfuelratioexpression"):
            if (r["fuelTypeID"] == cls.fuelType and r["sourceTypeID"] == cls.sourceType
                    and r["minModelYearID"] <= cls.modelYear <= r["maxModelYearID"]
                    and r["minAgeID"] <= self.age <= r["maxAgeID"]):
                self.expressions.setdefault(r["polProcessID"], []).append(r)

    @staticmethod
    def _high_ethanol_as_e10(f, e10, region):
        """MOVES evaluates E70/E85 fuel effects on E10-like properties: every property except RVP is taken from
        the region's e10fuelproperties row, else the national row, else kept (only when a national row exists).
        The pseudo-THC (pollutant 10001, E10 RVP) that MOVES also derives is not part of THC and is not produced."""
        if f["fuelSubtypeID"] not in _HIGH_ETHANOL_SUBTYPES or 0 not in e10:
            return f
        f = dict(f)
        for col in _E10_OVERRIDES:
            for row in (e10.get(region), e10[0]):
                if row is not None and row[col] is not None:
                    f[col] = row[col]
                    break
        return f

    def _air_conditioning(self, sc, hour):
        d, cls = self.d, self.cls
        month_group = _one([r["monthGroupID"] for r in d.table("monthofanyyear") if r["monthID"] == sc.month],
                           "unknown month")
        if hour is None:
            hour = sc.hourToCondition.index(self.cond.id)
        mgh = _one([r for r in d.table("monthgrouphour") if r["monthGroupID"] == month_group
                    and r["hourID"] == hour + 1], "no A/C terms for hour %d" % hour)
        self.fullac = {(r["polProcessID"], r["opModeID"]): r["fullACAdjustment"] for r in d.table("fullacadjustment")
                       if r["sourceTypeID"] == cls.sourceType}
        self.acf = 0.0
        if self.fullac:
            pen = _one([r["ACPenetrationFraction"] for r in d.table("sourcetypemodelyear")
                        if r["sourceTypeID"] == cls.sourceType and r["modelYearID"] == cls.modelYear],
                       "no A/C penetration")
            func = _one([r["functioningACFraction"] for r in d.table("sourcetypeage")
                         if r["sourceTypeID"] == cls.sourceType and r["ageID"] == self.age], "no functioning A/C")
            x = mgh["ACActivityTermA"] + self.hi * (mgh["ACActivityTermB"] + mgh["ACActivityTermC"] * self.hi)
            self.acf = min(max(x, 0.0), 1.0) * pen * func

    def _nox_k(self):
        rows = [r for r in self.d.table("noxhumidityadjust") if r["fuelTypeID"] == self.cls.fuelType]
        if not rows:
            return 1.0
        nha = rows[0]
        if nha["humidityNOxEq"] == "CFR 86":
            sh = min(max(self.sh, nha["humidityLowBound"]), nha["humidityUpBound"])
            return 1.0 - nha["humidityTermA"] * (sh - 10.71)
        if nha["humidityNOxEq"] == "CFR 1065":
            x = min(max(self.xh2o, nha["humidityLowBound"]), nha["humidityUpBound"])
            return 1.0 / (nha["humidityTermA"] * x + nha["humidityTermB"])
        return 1.0

    def _age_group(self):
        for r in self.d.table("agegroup"):
            lo, hi = _age_range(r["ageGroupID"])
            if lo <= self.age <= hi:
                return r["ageGroupID"]
        raise KeyError("no age group for age %d" % self.age)

    # -- per-pollutant factors -------------------------------------------
    def fuel_ratio(self, pp):
        """Step 2 and 8: market-share weighted fuel-effect ratio (GPA-blended)."""
        if not self.supply:
            return 1.0
        total = 0.0
        for _, _, props, ms in self.supply:
            ratio = 1.0
            for r in self.expressions.get(pp, ()):
                a = evaluate(r["fuelEffectRatioExpression"], props)
                b = evaluate(r["fuelEffectRatioGPAExpression"], props)
                ratio *= a + self.gpa * (b - a)
            total += ms * ratio
        return total

    def temperature_terms(self, pp):
        """(tempAdjustTermA, tempAdjustTermB) of temperatureadjustment for the class's regClass, else regClass 0."""
        cls = self.cls
        rows = [r for r in self.d.table("temperatureadjustment") if r["polProcessID"] == pp
                and r["fuelTypeID"] == cls.fuelType and r["minModelYearID"] <= cls.modelYear <= r["maxModelYearID"]]
        exact = [r for r in rows if r["regClassID"] == cls.regClass] or [r for r in rows if r["regClassID"] == 0]
        a = (exact[0]["tempAdjustTermA"] or 0.0) if exact else 0.0
        b = (exact[0]["tempAdjustTermB"] or 0.0) if exact else 0.0
        return a, b

    def temperature_factor(self, pp, negative=False):
        """Step 3 for running exhaust; negative says the base rate is below zero (EV regenerative braking)."""
        cls, t = self.cls, self.cond.tempF
        a, b = self.temperature_terms(pp)
        pollutant = pp // 100
        if pollutant == 91 and cls.fuelType == ELECTRIC:
            # cold-weather battery penalty; light duty only below a 67 F heat index; at project scale a
            # negative (regenerative) rate moves toward zero, so the penalty is subtracted from 1 for it
            adj = max((t - 72.0) * (a + b * (t - 72.0)), 0.0)
            if cls.sourceType < 40 and self.hi > 67:
                adj = 0.0
            return 1.0 - adj if negative else 1.0 + adj
        if pollutant in (112, 118):
            return math.exp(a * (72.0 - t)) if t <= 72.0 else 1.0
        if pollutant == 3:
            if cls.fuelType == 2:
                adj = (77.0 - t) * a if t <= 77.0 else 0.0
            else:
                adj = (t - 75.0) * (a + (t - 75.0) * b)
            return (1.0 + adj) * self.k
        return 1.0 + (t - 75.0) * (a + (t - 75.0) * b)

    def im_fraction(self, pp):
        """Step 5: share of vehicles under the inspection program for this pollutant."""
        if not self.sc.im:
            return 0.0
        d, cls, sc = self.d, self.cls, self.sc
        _, ppmy = _short_group(d, pp, cls.modelYear)
        total = 0.0
        coverage = d.select("imcoverage", (sc.county, sc.year),
                            lambda r: r["countyID"] == sc.county and r["yearID"] == sc.year)
        factors = d.select("imfactor", (cls.sourceType, cls.fuelType),
                           lambda r: r["sourceTypeID"] == cls.sourceType and r["fuelTypeID"] == cls.fuelType)
        for c in coverage:
            if (c["polProcessID"] != pp
                    or c["sourceTypeID"] != cls.sourceType or c["fuelTypeID"] != cls.fuelType
                    or c["useIMyn"] != "Y" or not c["begModelYearID"] <= cls.modelYear <= c["endModelYearID"]):
                continue
            for f in factors:
                if (f["polProcessID"] == pp and f["inspectFreq"] == c["inspectFreq"]
                        and f["testStandardsID"] == c["testStandardsID"] and f["sourceTypeID"] == cls.sourceType
                        and f["fuelTypeID"] == cls.fuelType and f["IMModelYearGroupID"] == ppmy["IMModelYearGroupID"]
                        and f["ageGroupID"] == self.age_group):
                    total += f["IMFactor"] * 0.01 * c["complianceFactor"]
        return total

    def ev_factor(self, pp):
        """Step 6: ICE fleet-average factor 1/(1 - e*m/((1-e) + e*m)), capped, for the polProcesses that
        fleetavgadjustment lists for the class's fleet-average group (THC and NOx for light duty)."""
        d, cls, sc = self.d, self.cls, self.sc
        # MOVES only builds EV sales fractions for model years from 40 years before the run year up to it
        if cls.fuelType == ELECTRIC or not sc.year - 40 <= cls.modelYear <= sc.year:
            return 1.0
        group = _one([r["fleetAvgGroupID"] for r in d.table("regulatoryclass") if r["regClassID"] == cls.regClass],
                     "unknown regClass %d" % cls.regClass)
        rows = [r for r in d.table("fleetavgadjustment") if r["polProcessID"] == pp and r["fleetAvgGroupID"] == group
                and r["beginModelYearID"] <= cls.modelYear <= r["endModelYearID"]]
        e = d.ev_fraction(cls.modelYear, group)
        if not rows or e is None or e == 1.0:
            return 1.0
        m = rows[0]["evMultiplier"]
        cap = rows[0]["adjustmentCap"]
        return min(1.0 / (1.0 - (e * m) / ((1.0 - e) + e * m)), 1e99 if cap is None else cap)

    def rate_adjustment(self, pp):
        cls = self.cls
        for r in self.d.table("emissionrateadjustment"):
            if (r["polProcessID"] == pp and r["sourceTypeID"] == cls.sourceType and r["regClassID"] == cls.regClass
                    and r["fuelTypeID"] == cls.fuelType
                    and r["beginModelYearID"] <= cls.modelYear <= r["endModelYearID"]):
                return r["emissionRateAdjustment"]
        return 1.0

    def ev_efficiency(self, pp):
        """Battery x charging efficiency for electric classes (energy is reported at the wall)."""
        cls = self.cls
        if cls.fuelType != ELECTRIC:
            return 1.0
        for r in self.d.table("evefficiency"):
            if (r["polProcessID"] == pp and r["sourceTypeID"] == cls.sourceType and r["regClassID"] == cls.regClass
                    and r["ageGroupID"] == self.age_group
                    and r["beginModelYearID"] <= cls.modelYear <= r["endModelYearID"]):
                return r["batteryEfficiency"] * r["chargingEfficiency"]
        raise KeyError("no evefficiency row for polProcess %d, %s, age group %d" % (pp, cls.name(), self.age_group))

    def sulfate_split(self, process=1):
        """Step 9: fuel-sulfur-weighted sulfate and water shares of non-EC PM, plus the base fractions."""
        cls = self.cls
        s = _one([r for r in self.d.table("sulfatefractions") if r["processID"] == process
                  and r["fuelTypeID"] == cls.fuelType
                  and r["sourceTypeID"] == cls.sourceType
                  and r["minModelYearID"] <= cls.modelYear <= r["maxModelYearID"]],
                 "no sulfate fractions")
        so4 = h2o = 0.0
        for f, _, _, ms in self.supply:
            mult = 1 + s["BaseFuelSulfateFraction"] * ((float(f["sulfurLevel"] or 0) / s["BaseFuelSulfurLevel"]) - 1)
            so4 += ms * s["SulfatenonECPMFraction"] * mult
            h2o += ms * s["H2OnonECPMFraction"] * mult
        return so4, h2o, max(1 - s["H2OnonECPMFraction"] - s["SulfatenonECPMFraction"], 0.0)


def _rates_for_fuel(db, sc, cls, cond, hour):
    """Rates for a class that burns exactly its own fuel type (the whole chain, without usage mixing)."""
    if cls.fuelType == ELECTRIC and cls.engTech != 30:
        raise ValueError("fuel-cell classes are not validated against MOVES (class %s)" % cls.name())
    d = _data(db)
    ch = _Chain(d, sc, cls, cond, hour)
    bins = _bins_for(d, cls)
    store = d.bin_rates(set(bins.values()))
    energy = store["emissionrate"][bins[ENERGY]]
    by_age = store["emissionratebyage"]
    modes = sorted(op for (pp, op) in energy if pp == ENERGY)
    if not modes:
        raise KeyError("no energy rates for source bin %d (%s)" % (bins[ENERGY], cls.name()))
    factors = {}
    for pp in bins:
        factors[pp] = (ch.fuel_ratio(pp) * ch.ev_factor(pp), ch.im_fraction(pp), ch.rate_adjustment(pp),
                       {neg: ch.temperature_factor(pp, neg) for neg in (False, True)}, ch.ev_efficiency(pp))

    def final(pp, op, row):
        base, im, era, temperature, efficiency = factors[pp]
        # A/C adds fullACAdjustment-1 of the rate; at project scale MOVES subtracts it from a negative
        # (regenerative braking) rate so that A/C load makes the rate more positive. That only happens for
        # electric classes; ICE rates are never negative.
        negative = row["meanBaseRate"] < 0
        fac = ch.acf * (ch.fullac.get((pp, op), 1.0) - 1.0)

        def one(rate):
            r = rate * base * temperature[negative]
            return r - r * fac if negative else r + r * fac
        return ((1.0 - im) * one(row["meanBaseRate"]) + im * one(row["meanBaseRateIM"])) * era / efficiency

    def age_row(pp, op):
        try:
            return by_age[bins[pp]][(pp, op, ch.age_group)]
        except KeyError:
            raise KeyError("no emissionRateByAge for polProcess %d, opMode %d, age group %d, bin %d"
                           % (pp, op, ch.age_group, bins[pp])) from None

    out = {}
    if cls.fuelType == ELECTRIC:
        for op in modes:
            out[op] = dict.fromkeys(("co2_gh", "nox_gh", "co_gh", "thc_gh", "pm25_gh", "ec_gh", "nonec_gh",
                                     "so4_gh", "h2o_gh"), 0.0)
            out[op]["energy_kJh"] = final(ENERGY, op, energy[(ENERGY, op)])
        return out
    so4_share, h2o_share, other_share = ch.sulfate_split()
    other_fuel = ch.fuel_ratio(_NONEC_NONSO4_FUEL_PP)
    for op in modes:
        energy_kj = final(ENERGY, op, energy[(ENERGY, op)])
        ec = final(EC, op, age_row(EC, op))
        nonec = final(NONEC, op, age_row(NONEC, op))
        so4, h2o = nonec * so4_share, nonec * h2o_share
        nonec_total = nonec * other_share * other_fuel + so4 + h2o
        out[op] = {
            "energy_kJh": energy_kj,
            "co2_gh": energy_kj * ch.co2_per_kj,
            "nox_gh": final(NOX, op, age_row(NOX, op)),
            "co_gh": final(CO, op, age_row(CO, op)),
            "thc_gh": final(THC, op, age_row(THC, op)),
            "pm25_gh": ec + nonec_total,
            "ec_gh": ec, "nonec_gh": nonec_total, "so4_gh": so4, "h2o_gh": h2o,
        }
    return out


def _fuel_usage(d, sc, cls):
    """[(fuel type actually burned, fraction)] for the class's fuel from fuelusagefraction.

    Every result path calls _check_fuel_usage_groups first, which refuses a class with rows of a model-year group
    other than 0, so results only ever see group-0 rows. The preference of the class's own group over group 0 below
    is reached only by the warm-up prefetches (start, wear, hotelling), which list the fuels to fetch before any
    check. The fractions must sum to 1. A fuel the table never lists burns itself; a listed fuel without rows for
    this county and fuel year is an error."""
    fuel_year = _one([r["fuelYearID"] for r in d.table("year") if r["yearID"] == sc.year], "unknown year")
    if "usage_fuels" not in d._tables:
        d._tables["usage_fuels"] = {r["sourceBinFuelTypeID"] for r in d.db.rows("fuelusagefraction")}
    if cls.fuelType not in d._tables["usage_fuels"]:
        return [(cls.fuelType, 1.0)]
    group = d.ppmy().get((ENERGY, cls.modelYear), {}).get("modelYearGroupID")
    rows = [r for r in d.select("fuelusagefraction", (sc.county, fuel_year),
                                lambda r: r["countyID"] == sc.county and r["fuelYearID"] == fuel_year)
            if r["sourceBinFuelTypeID"] == cls.fuelType]
    rows = [r for r in rows if r["modelYearGroupID"] == group] or [r for r in rows if r["modelYearGroupID"] == 0]
    usage = [(r["fuelSupplyFuelTypeID"], r["usageFraction"]) for r in rows if r["usageFraction"] != 0]
    if not usage:
        raise KeyError("fuelusagefraction has no rows for fuel %d, county %d, fuel year %d (%s)"
                       % (cls.fuelType, sc.county, fuel_year, cls.name()))
    if abs(sum(f for _, f in usage) - 1.0) > 1e-6:
        raise ValueError("fuelusagefraction for fuel %d, county %d, fuel year %d sums to %.6f, not 1 (%s)"
                         % (cls.fuelType, sc.county, fuel_year, sum(f for _, f in usage), cls.name()))
    return usage


def _check_fuel_usage_groups(d, sc, cls):
    """Refuse a class whose fuel has fuelusagefraction rows of a model-year group other than 0.

    MOVES joins the fuel usage to each source bin by that bin's own model-year group, which differs between the
    polProcesses of one class (tire bins: group 0 only), while _fuel_usage takes the energy polProcess's group for
    all of them. The two agree only while all rows are group 0, as in the default databases; anything else would
    deviate silently, so every chain (running, start, wear, hotelling) calls this first."""
    fuel_year = _one([r["fuelYearID"] for r in d.table("year") if r["yearID"] == sc.year], "unknown year")
    rows = d.select("fuelusagefraction", (sc.county, fuel_year),
                    lambda r: r["countyID"] == sc.county and r["fuelYearID"] == fuel_year)
    if any(r["sourceBinFuelTypeID"] == cls.fuelType and r["modelYearGroupID"] != 0 for r in rows):
        raise ValueError("class %s: fuelusagefraction has rows of a model-year group other than 0 for fuel %d, county "
                         "%d, fuel year %d; MOVES joins them by each source bin's own group, which is not reproduced" %
                         (cls.name(), cls.fuelType, sc.county, fuel_year))


def _check_market_shares(total, fuel_type, wanted):
    """MOVES fuel supplies sum to 1 per fuel type within a region, fuel year and month group: any other total would
    silently scale the fuel effects and the carbon content."""
    if abs(total - 1.0) > 1e-6:
        raise ValueError("fuelsupply market shares of fuel type %d sum to %.6f, not 1, in region %d, fuel year %d, "
                         "month group %d" % ((fuel_type, total) + tuple(wanted)))


def fuel_properties(db, sc, fuel_type):
    """(energy content MJ/kg, density g/l) of a fuel type in the scenario's county, fuel year and month group.

    The energy content is the fuel-supply market-share weighted fuelsubtype.energyContent; the density is
    MOVES fueltype.fuelDensity (g/gal) converted to g/l, None where MOVES has none (CNG)."""
    d = _data(db)
    memo = ("fuel_properties", sc.county, sc.year, sc.month, fuel_type)
    if memo in d._tables:
        return d._tables[memo]
    density = next((r["fuelDensity"] for r in d.table("fueltype") if r["fuelTypeID"] == fuel_type), None)
    fuel_year = _one([r["fuelYearID"] for r in d.table("year") if r["yearID"] == sc.year], "unknown year")
    month_group = _one([r["monthGroupID"] for r in d.table("monthofanyyear") if r["monthID"] == sc.month],
                       "unknown month")
    region = _one([r["regionID"] for r in d.table("regioncounty")
                   if r["countyID"] == sc.county and r["fuelYearID"] == fuel_year and r["regionCodeID"] == 1],
                  "no fuel region for county")
    subtype = {r["fuelSubtypeID"]: r for r in d.table("fuelsubtype")}
    formulation = {r["fuelFormulationID"]: r["fuelSubtypeID"] for r in d.table("fuelformulation")}
    wanted = (region, fuel_year, month_group)
    total = weighted = shares = 0.0
    for r in d.select("fuelsupply", wanted,
                      lambda r: (r["fuelRegionID"], r["fuelYearID"], r["monthGroupID"]) == wanted):
        st = subtype[formulation[r["fuelFormulationID"]]]
        if st["fuelTypeID"] == fuel_type:
            shares += r["marketShare"]
        if (st["fuelTypeID"] == fuel_type and r["marketShare"]
                and (st["energyContent"] is None or st["energyContent"] <= 0)):
            raise KeyError("fuel subtype %d (fuel type %d) has a market share of %r but an energy content of %r"
                           % (st["fuelSubtypeID"], fuel_type, r["marketShare"], st["energyContent"]))
        if st["fuelTypeID"] == fuel_type and r["marketShare"]:
            total += r["marketShare"]
            weighted += r["marketShare"] * st["energyContent"]
    if total == 0:
        raise KeyError("no fuel supply with an energy content for fuel type %d" % fuel_type)
    _check_market_shares(shares, fuel_type, wanted)
    d._tables[memo] = weighted / total, (None if density is None else density / LITRES_PER_GALLON)
    return d._tables[memo]


def _with_fuel(db, sc, fuel, rates, keys=("energy_kJh", "fuel_gh", "fuel_mlh")):
    """rates with the fuel mass (g/h) and volume (ml/h, None without a density) of the fuel burned; electricity 0.
    keys names the energy (kJ), fuel mass (g) and volume (ml) entries."""
    energy, mass, volume = keys
    if fuel == ELECTRIC:
        for vals in rates.values():
            vals[mass] = vals[volume] = 0.0
        return rates
    content, density = fuel_properties(db, sc, fuel)
    for vals in rates.values():
        vals[mass] = vals[energy] / content   # kJ over MJ/kg is g
        vals[volume] = None if density is None else vals[mass] / density * 1000.0
    return rates


def _mix(parts):
    """The usage-weighted sum of [(fraction, {outer key: {key: value}})] (running: opMode, wear: process)."""
    out = None
    for fraction, part in parts:
        if out is None:
            out = {op: dict.fromkeys(vals, 0.0) for op, vals in part.items()}
        for op, vals in part.items():
            for k, v in vals.items():
                # the volume of a mix is unknown when any burned fuel has no density
                out[op][k] = None if v is None or out[op][k] is None else out[op][k] + fraction * v
    return out


def running_rates(db, sc, cls, cond, hour=None, with_fuel=False):
    """Final running-exhaust rates per operating mode for one class under one weather condition.

    hour is the 0-based hour of day (MOVES hourID - 1) whose A/C activity terms apply; the default is
    the first hour that sc.hourToCondition maps to cond. Returns {opMode: {"energy_kJh", "co2_gh",
    "nox_gh", "co_gh", "thc_gh", "pm25_gh", "ec_gh", "nonec_gh", "so4_gh", "h2o_gh"}}.

    With with_fuel, each mode also has fuel_gh and fuel_mlh, the mass (g/h) and volume (ml/h) of the fuel burned:
    energy over the energy content (and density) of each burned fuel, weighted by usage. They are 0 for electricity,
    and fuel_mlh is None for a fuel without a density (CNG). This needs the fueltype and fuelsubtype.energyContent
    tables, which the rate chain itself does not.

    MOVES maps the fuel a vehicle is equipped for onto the fuel it burns with fuelusagefraction: a flex-fuel
    class (fuel 5) burns gasoline most of the time and E85 the rest. Its rate is the usage-weighted mix of
    the rates of the bins for each burned fuel (same engine technology and regulatory class), each with that
    fuel's own supply, carbon content and fuel effects. In the default database only fuel 5 differs from identity.
    """
    d = _data(db)
    _check_fuel_usage_groups(d, sc, cls)
    usage = _fuel_usage(d, sc, cls)
    parts = []
    for fuel, fraction in usage:
        part = _rates_for_fuel(db, sc, dataclasses.replace(cls, fuelType=fuel), cond, hour)
        parts.append((fraction, _with_fuel(db, sc, fuel, part) if with_fuel else part))
    return _mix(parts)
