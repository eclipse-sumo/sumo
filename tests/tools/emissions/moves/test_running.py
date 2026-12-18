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

# @file    test_running.py
# @author  Justin Stewart
# @date    2026-11-20

import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'tools'))
from emissions.moves import movesdb, running  # noqa: E402
from emissions.moves.scenario import ClassKey, Condition, Scenario  # noqa: E402

BIN = 1010120380000000000   # fuel 1, engTech 1, regClass 20, short model-year group 38
PPS = (9101, 101, 201, 301, 11201, 11801)


def write_dump(tables, path):
    """Write {table: (columns, rows)} as a mysqldump-style file the reader understands."""
    def lit(v):
        if v is None:
            return "NULL"
        if isinstance(v, str):
            return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"
        return repr(v)
    with open(path, "w") as f:
        for name, (cols, rows) in tables.items():
            f.write("CREATE TABLE `%s` (\n" % name)
            f.write(",\n".join("  `%s` int(11) DEFAULT NULL" % c for c in cols) + "\n) ENGINE=InnoDB;\n")
            if rows:
                f.write("INSERT INTO `%s` VALUES %s;\n" % (
                    name, ",".join("(" + ",".join(lit(v) for v in r) + ")" for r in rows)))
        f.write("-- Dump completed on 2026-01-01  0:00:00\n")


def world():
    """A made-up county with two gasoline formulations (E0 60 %, E10 40 %) and one car bin. Every number is invented."""
    t = {}
    t["county"] = (["countyID", "GPAFract", "barometricPressure"], [[9001, 0.0, 30.0]])
    t["year"] = (["yearID", "fuelYearID"], [[2018, 2024], [2020, 2024], [2024, 2024]])
    t["monthofanyyear"] = (["monthID", "monthGroupID"], [[5, 5]])
    t["regioncounty"] = (["regionID", "countyID", "regionCodeID", "fuelYearID"], [[100, 9001, 1, 2024]])
    t["fuelsubtype"] = (["fuelSubtypeID", "fuelTypeID", "carbonContent", "oxidationFraction"],
                        [[10, 1, 0.02, 1.0], [12, 1, 0.021, 0.99], [20, 2, 0.03, 1.0],
                         [51, 5, 0.015, 1.0]])
    ff = ["fuelFormulationID", "fuelSubtypeID", "RVP", "sulfurLevel", "ETOHVolume", "MTBEVolume", "ETBEVolume",
          "TAMEVolume", "aromaticContent", "olefinContent", "benzeneContent", "e200", "e300", "PAHContent",
          "BioDieselEsterVolume", "T50", "T90"]
    t["fuelformulation"] = (ff, [[1, 10, 7.0, 10.0, 0.0] + [0] * 12, [2, 12, 7.0, 30.0, 10.0] + [0] * 12,
                                 [3, 20, 0, 15.0, 0] + [0] * 12,
                                 [4, 51, 6.0, 8.0, 74.0] + [0] * 12])
    t["fuelsupply"] = (["fuelRegionID", "fuelYearID", "monthGroupID", "fuelFormulationID", "marketShare"],
                       [[100, 2024, 5, 1, 0.6], [100, 2024, 5, 2, 0.4], [100, 2024, 5, 3, 1.0],
                        [100, 2024, 5, 4, 1.0]])
    t["generalfuelratioexpression"] = (["fuelTypeID", "polProcessID", "minModelYearID", "maxModelYearID", "minAgeID",
                                        "maxAgeID", "sourceTypeID", "fuelEffectRatioExpression",
                                        "fuelEffectRatioGPAExpression"], [])
    t["agegroup"] = (["ageGroupID"], [[3], [405], [607], [809]])
    t["modelyeargroup"] = (["modelYearGroupID", "shortModYrGroupID"], [[20152020, 38]])
    t["pollutantprocessmodelyear"] = (["polProcessID", "modelYearID", "modelYearGroupID", "IMModelYearGroupID"],
                                      [[pp, 2018, 20152020, 20152020] for pp in PPS])
    t["emissionrate"] = (["sourceBinID", "polProcessID", "opModeID", "meanBaseRate", "meanBaseRateIM"],
                         [[BIN, 9101, 1, 30000.0, 30000.0], [BIN, 9101, 21, 60000.0, 60000.0]])
    rba = []
    for op, scale in ((1, 1.0), (21, 4.0)):
        for ag, ageScale in ((3, 1.0), (405, 1.5), (607, 2.0), (809, 3.0)):
            for pp, v, vim in ((101, 0.1, 0.1), (201, 0.5, 0.5), (301, 0.2, 0.3),
                               (11201, 0.01, 0.01), (11801, 0.02, 0.02)):
                rba.append([BIN, pp, op, ag, v * scale * ageScale, vim * scale * ageScale])
    t["emissionratebyage"] = (["sourceBinID", "polProcessID", "opModeID", "ageGroupID", "meanBaseRate",
                               "meanBaseRateIM"], rba)
    t["monthgrouphour"] = (["monthGroupID", "hourID", "ACActivityTermA", "ACActivityTermB", "ACActivityTermC"],
                           [[5, 17, -6.0, 0.1, 0.0]])
    t["fullacadjustment"] = (["sourceTypeID", "polProcessID", "opModeID", "fullACAdjustment"], [])
    t["sourcetypemodelyear"] = (["sourceTypeID", "modelYearID", "ACPenetrationFraction"], [[21, 2018, 0.5]])
    t["sourcetypeage"] = (["sourceTypeID", "ageID", "functioningACFraction"], [[21, a, 0.8] for a in range(0, 12)])
    t["noxhumidityadjust"] = (["fuelTypeID", "humidityNOxEq", "humidityTermA", "humidityTermB", "humidityLowBound",
                               "humidityUpBound"], [[1, "CFR 86", 0.0, None, 2.0, 15.0],
                                                    [2, "CFR 1065", 0.0, 1.0, 0.003, 0.03]])
    t["temperatureadjustment"] = (["polProcessID", "fuelTypeID", "regClassID", "minModelYearID", "maxModelYearID",
                                   "tempAdjustTermA", "tempAdjustTermB"], [])
    t["imcoverage"] = (["polProcessID", "countyID", "yearID", "sourceTypeID", "fuelTypeID", "begModelYearID",
                        "endModelYearID", "inspectFreq", "testStandardsID", "useIMyn", "complianceFactor"], [])
    t["imfactor"] = (["polProcessID", "inspectFreq", "testStandardsID", "sourceTypeID", "fuelTypeID",
                      "IMModelYearGroupID", "ageGroupID", "IMFactor"], [])
    t["emissionrateadjustment"] = (["polProcessID", "sourceTypeID", "regClassID", "fuelTypeID", "beginModelYearID",
                                    "endModelYearID", "emissionRateAdjustment"], [])
    t["fleetavgadjustment"] = (["polProcessID", "beginModelYearID", "endModelYearID", "fleetAvgGroupID", "evMultiplier",
                                "adjustmentCap"], [])
    t["regulatoryclass"] = (["regClassID", "fleetAvgGroupID"], [[20, 1], [30, 1]])
    t["sourcetypeyear"] = (["yearID", "sourceTypeID", "sourceTypePopulation"], [[2018, 21, 1000.0]])
    t["sourcetypeagedistribution"] = (["sourceTypeID", "yearID", "ageID", "ageFraction"], [[21, 2018, 0, 0.1]])
    t["samplevehiclepopulation"] = (["sourceTypeID", "modelYearID", "fuelTypeID", "regClassID", "stmyFraction"],
                                    [[21, 2018, 1, 20, 1.0]])
    t["fuelusagefraction"] = (["countyID", "fuelYearID", "modelYearGroupID", "sourceBinFuelTypeID",
                               "fuelSupplyFuelTypeID", "usageFraction"], [])
    t["evefficiency"] = (["polProcessID", "sourceTypeID", "regClassID", "ageGroupID", "beginModelYearID",
                          "endModelYearID", "batteryEfficiency", "chargingEfficiency"],
                         [[9101, 21, 20, 607, 1950, 2060, 0.9, 0.8], [9101, 21, 20, 3, 1950, 2060, 0.5, 0.5]])
    t["e10fuelproperties"] = (["fuelRegionID", "fuelYearID", "monthGroupID", "RVP", "sulfurLevel", "ETOHVolume",
                               "MTBEVolume", "ETBEVolume", "TAMEVolume", "aromaticContent", "olefinContent",
                               "benzeneContent", "e200", "e300", "BioDieselEsterVolume", "CetaneIndex", "PAHContent",
                               "T50", "T90"],
                              [[0, 2024, 5, 8.2, None, None] + [0] * 3 + [None] * 10,
                               [100, 2024, 5, 8.4, 9.0, 10.0] + [0] * 3 + [None] * 10])
    t["sulfatefractions"] = (["processID", "fuelTypeID", "sourceTypeID", "minModelYearID", "maxModelYearID",
                              "SulfatenonECPMFraction", "H2OnonECPMFraction", "BaseFuelSulfurLevel",
                              "BaseFuelSulfateFraction"], [[1, 1, 21, 1940, 2060, 0.05, 0.02, 40.0, 0.6],
                                                           [1, 5, 21, 1940, 2060, 0.05, 0.02, 40.0, 0.6]])
    return t


class RunningCase(unittest.TestCase):
    year = 2024
    cls = ClassKey(21, 20, 1, 1, 2018)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = world()

    def rates(self, tempF=60.0, rh=50.0, im=True, cls=None, hour=16, year=None):
        path = os.path.join(self.tmp.name, "dump.sql")
        write_dump(self.t, path)
        db = movesdb.open_dump(path)
        cond = Condition(0, tempF, rh, None)
        sc = Scenario(9001, year or self.year, 5, 5, [cond], [0] * 24, im)
        return running.running_rates(db, sc, cls or self.cls, cond, hour=hour)

    def humidity_terms(self, gasoline=None, diesel=None):
        """Switch the NOx humidity factor on (it is neutral, K = 1, in the base world)."""
        if gasoline:
            self.t["noxhumidityadjust"][1][0][2] = gasoline
        if diesel:
            self.t["noxhumidityadjust"][1][1][2:4] = diesel

    def add(self, table, *rows):
        self.t[table][1].extend(rows)


class TestChain(RunningCase):

    def test_source_bin_id_encoding(self):
        # The bin id is how rates are keyed in the default DB; a digit out of place finds no rates.
        self.assertEqual(running.source_bin_id(1, 1, 20, 38), BIN)
        self.assertEqual(running.source_bin_id(2, 1, 46, 5), 1020146050000000000)

    def test_class_key_round_trip(self):
        self.assertEqual(self.cls.name(), "21_20_1_1_2018")
        self.assertEqual(ClassKey.parse("52_46_2_1_2018"), ClassKey(52, 46, 2, 1, 2018))
        with self.assertRaises(ValueError):
            ClassKey.parse("21_20_1")

    def test_missing_bin_fails_loudly(self):
        with self.assertRaises(KeyError):
            self.rates(cls=ClassKey(21, 20, 1, 1, 2019))   # no model-year group for 2019

    def test_age_group_from_year_minus_my(self):
        # Pollutant rates differ by age group; the age is the run year minus the model year.
        r2020 = self.rates(year=2020)[1]    # age 2 -> group 3
        r2024 = self.rates(year=2024)[1]    # age 6 -> group 607
        self.assertAlmostEqual(r2024["thc_gh"] / r2020["thc_gh"], 2.0, places=9)
        # energy has no age dimension
        self.assertEqual(r2024["energy_kJh"], r2020["energy_kJh"])

    def test_energy_and_pollutants_come_from_their_own_tables(self):
        r = self.rates(60.0, 50.0)
        self.assertEqual(r[1]["energy_kJh"], 30000.0)
        self.assertAlmostEqual(r[21]["thc_gh"], 0.1 * 4.0 * 2.0)   # opMode scale 4, age group 607 scale 2

    def test_ac_factor_clamps_to_zero_when_cool(self):
        self.add("fullacadjustment", [21, 9101, 1, 1.5])
        cool = self.rates(tempF=50.0)[1]["energy_kJh"]
        hot = self.rates(tempF=100.0, rh=60.0)[1]["energy_kJh"]
        self.assertEqual(cool, 30000.0)   # a cold day costs no A/C energy even though the table says 1.5
        # hot enough that the activity term saturates at 1; penetration 0.5 x functioning 0.8
        self.assertAlmostEqual(hot, 30000.0 * (1 + 0.5 * 0.8 * 0.5), places=6)

    def test_ac_uses_the_hour_asked_for(self):
        self.add("monthgrouphour", [5, 3, 9.0, 0.0, 0.0])   # hour index 2 is always at full A/C activity
        self.add("fullacadjustment", [21, 9101, 1, 1.5])
        self.assertEqual(self.rates(tempF=50.0, hour=16)[1]["energy_kJh"], 30000.0)
        self.assertAlmostEqual(self.rates(tempF=50.0, hour=2)[1]["energy_kJh"], 30000.0 * 1.2)

    def test_im_blend_uses_meanBaseRateIM_by_coverage(self):
        # Inspected vehicles get the IM column; the share is IMFactor x compliance(%) / 100.
        self.add("imcoverage", [301, 9001, 2024, 21, 1, 2010, 2020, 2, 11, "Y", 50.0])
        self.add("imfactor", [301, 2, 11, 21, 1, 20152020, 607, 0.4])
        r = self.rates()[1]
        share = 0.4 * 50.0 * 0.01
        self.assertAlmostEqual(r["nox_gh"], (1 - share) * 0.2 * 2.0 + share * 0.3 * 2.0, places=9)
        self.assertAlmostEqual(r["co_gh"], 0.5 * 2.0, places=9)   # no coverage row for CO

    def test_im_off_by_flag_or_by_useIMyn_N(self):
        self.add("imfactor", [301, 2, 11, 21, 1, 20152020, 607, 0.4])
        self.add("imcoverage", [301, 9001, 2024, 21, 1, 2010, 2020, 2, 11, "N", 50.0])
        self.assertAlmostEqual(self.rates()[1]["nox_gh"], 0.2 * 2.0, places=9)
        self.t["imcoverage"][1][0][9] = "Y"
        self.assertNotAlmostEqual(self.rates()[1]["nox_gh"], 0.2 * 2.0, places=3)
        self.assertAlmostEqual(self.rates(im=False)[1]["nox_gh"], 0.2 * 2.0, places=9)

    def test_ev_fleet_factor_applies_only_to_listed_polprocesses(self):
        # e = 0.2 EV share of age-0 sales, multiplier 2 -> 1/(1 - 0.4/(0.8 + 0.4)) = 1.5
        self.add("samplevehiclepopulation", [21, 2018, 9, 20, 0.25])   # 0.25 EV of 1.25 total = 0.2
        self.add("fleetavgadjustment", [101, 2017, 2026, 1, 2.0, None], [301, 2017, 2026, 1, 2.0, None])
        r = self.rates()[1]
        self.assertAlmostEqual(r["thc_gh"], 0.1 * 2.0 * 1.5, places=9)
        self.assertAlmostEqual(r["nox_gh"], 0.2 * 2.0 * 1.5, places=9)
        self.assertEqual(r["energy_kJh"], 30000.0)
        self.assertAlmostEqual(r["co_gh"], 0.5 * 2.0, places=9)

    def test_ev_fleet_factor_is_capped(self):
        self.add("samplevehiclepopulation", [21, 2018, 9, 20, 0.25])
        self.add("fleetavgadjustment", [301, 2017, 2026, 1, 2.0, 1.4])
        self.assertAlmostEqual(self.rates()[1]["nox_gh"], 0.2 * 2.0 * 1.4, places=9)

    def test_nox_humidity_k_applied(self):
        # Dry air is clamped at 2 g/kg and saturated hot air at 15 g/kg, so K is known exactly.
        self.humidity_terms(gasoline=0.05)
        dry = self.rates(tempF=20.0, rh=5.0)[1]
        wet = self.rates(tempF=100.0, rh=100.0)[1]
        self.assertAlmostEqual(dry["nox_gh"], 0.2 * 2.0 * (1 - 0.05 * (2.0 - 10.71)), places=9)
        self.assertAlmostEqual(wet["nox_gh"], 0.2 * 2.0 * (1 - 0.05 * (15.0 - 10.71)), places=9)
        self.assertAlmostEqual(dry["co_gh"], 0.5 * 2.0, places=9)   # K is a NOx-only factor

    def test_diesel_nox_humidity_uses_mole_fraction_form(self):
        diesel = ClassKey(21, 20, 2, 1, 2018)
        bin2 = 1020120380000000000
        self.t["emissionrate"][1].append([bin2, 9101, 1, 40000.0, 40000.0])
        for ag in (3, 405, 607, 809):
            for pp, v in ((101, 0.1), (201, 0.5), (301, 0.2), (11201, 0.01), (11801, 0.02)):
                self.add("emissionratebyage", [bin2, pp, 1, ag, v, v])
        self.add("sulfatefractions", [1, 2, 21, 1940, 2060, 0.05, 0.02, 40.0, 0.6])
        self.humidity_terms(diesel=[5.0, 0.9])
        r = self.rates(tempF=100.0, rh=100.0, cls=diesel)[1]
        self.assertAlmostEqual(r["nox_gh"], 0.2 / (5.0 * 0.03 + 0.9), places=9)

    def test_temperature_terms(self):
        # THC polynomial about 75 F, PM exp() below 72 F; terms keyed by regClass 0 (any) or the class's own.
        self.add("temperatureadjustment", [101, 1, 0, 1950, 2060, 0.002, 0.0001],
                 [11201, 1, 20, 2000, 2060, 0.02, None], [11201, 1, 0, 2000, 2060, 0.5, None])
        r = self.rates(tempF=65.0)[1]
        self.assertAlmostEqual(r["thc_gh"], 0.1 * 2.0 * (1 + (-10.0) * (0.002 + (-10.0) * 0.0001)), places=9)
        self.assertAlmostEqual(r["ec_gh"], 0.01 * 2.0 * math.exp(0.02 * (72.0 - 65.0)), places=9)
        self.assertAlmostEqual(self.rates(tempF=80.0)[1]["ec_gh"], 0.01 * 2.0, places=9)   # no PM term above 72 F

    def test_fuel_effects_are_share_weighted_and_blend_gpa(self):
        # E0 (60 %) ratio 1.0, E10 (40 %) ratio 1.1 (non-GPA) or 1.2 (GPA); GPAFract 0.5 -> 1.15.
        self.t["county"][1][0][1] = 0.5
        self.add("generalfuelratioexpression",
                 [1, 101, 1950, 2060, 0, 40, 21, "1+0.01*ETOHVolume", "1+0.02*ETOHVolume"],
                 [1, 101, 1950, 2060, 0, 40, 31, "99", "99"],      # another source type: ignored
                 [1, 201, 2020, 2060, 0, 40, 21, "99", "99"])      # other model years: ignored
        r = self.rates()[1]
        self.assertAlmostEqual(r["thc_gh"], 0.1 * 2.0 * (0.6 * 1.0 + 0.4 * 1.15), places=9)
        self.assertAlmostEqual(r["co_gh"], 0.5 * 2.0, places=9)

    def test_emission_rate_adjustment_scales_after_the_rest(self):
        self.add("emissionrateadjustment", [9101, 21, 20, 1, 2018, 2018, 0.9], [9101, 21, 20, 1, 2019, 2030, 0.1])
        self.assertAlmostEqual(self.rates()[1]["energy_kJh"], 30000.0 * 0.9, places=9)

    def test_co2_from_energy_and_carbon(self):
        # g CO2 = kJ x sum(share x carbon x oxidation) x 44/12 over the county's gasoline formulations
        r = self.rates()[1]
        per_kj = (0.6 * 0.02 * 1.0 + 0.4 * 0.021 * 0.99) * 44.0 / 12.0
        self.assertAlmostEqual(r["co2_gh"], 30000.0 * per_kj, places=6)

    def test_pm25_is_sum_of_species(self):
        r = self.rates()[1]
        self.assertAlmostEqual(r["pm25_gh"], r["ec_gh"] + r["nonec_gh"], places=12)
        self.assertAlmostEqual(r["nonec_gh"], r["so4_gh"] + r["h2o_gh"] + 0.02 * 2.0 * (1 - 0.05 - 0.02), places=12)
        # sulfate scales with fuel sulfur relative to the base level (40 ppm): E0 at 10 ppm, E10 at 30 ppm
        mult = 0.6 * (1 + 0.6 * (10.0 / 40.0 - 1)) + 0.4 * (1 + 0.6 * (30.0 / 40.0 - 1))
        self.assertAlmostEqual(r["so4_gh"], 0.02 * 2.0 * 0.05 * mult, places=12)
        self.assertAlmostEqual(r["h2o_gh"], 0.02 * 2.0 * 0.02 * mult, places=12)

    def test_rates_are_cached_per_dump(self):
        path = os.path.join(self.tmp.name, "dump.sql")
        write_dump(self.t, path)
        db = movesdb.open_dump(path)
        cond = Condition(0, 60.0, 50.0, None)
        sc = Scenario(9001, 2024, 5, 5, [cond], [0] * 24)
        a = running.running_rates(db, sc, self.cls, cond, hour=16)
        os.remove(path)   # the second call must not need to read the dump again
        b = running.running_rates(db, sc, self.cls, cond, hour=16)
        self.assertEqual(a, b)


class TestFuelSupplyChecks(RunningCase):

    def test_market_shares_must_sum_to_one(self):
        # MOVES fuel supplies sum to 1 per fuel type, region, fuel year and month group; 0.9 would silently scale every
        # fuel effect and the carbon content down by a tenth
        self.t["fuelsupply"][1][1][-1] = 0.3
        msg = r"market shares.*fuel type 1.*region 100.*fuel year 2024.*month group 5"
        with self.assertRaisesRegex(ValueError, msg):
            self.rates()
        self.t["fuelsupply"][1][1][-1] = 0.4 + 5e-7   # within the tolerance
        self.assertGreater(self.rates()[1]["energy_kJh"], 0.0)
        self.t["fuelsupply"][1][1][-1] = 0.4 + 2e-6   # just outside: a loosened tolerance must fail here
        with self.assertRaisesRegex(ValueError, msg):
            self.rates()

    def fuel_properties(self):
        cols, rows = self.t["fuelsubtype"]
        if "energyContent" not in cols:
            self.t["fuelsubtype"] = (cols + ["energyContent"], [r + [43.0] for r in rows])
        self.t["fueltype"] = (["fuelTypeID", "fuelDensity"], [[1, 2800]])
        path = os.path.join(self.tmp.name, "dump.sql")
        write_dump(self.t, path)
        sc = Scenario(9001, 2024, 5, 5, [Condition(0, 60.0, 50.0, None)], [0] * 24)
        return running.fuel_properties(movesdb.open_dump(path), sc, 1)

    def test_fuel_properties_refuses_market_shares_not_summing_to_one(self):
        # the importer's fuel mass comes from fuel_properties, not from the chain: it needs its own check
        self.assertAlmostEqual(self.fuel_properties()[0], 43.0)
        self.t["fuelsupply"][1][1][-1] = 0.3
        with self.assertRaisesRegex(ValueError, r"market shares.*fuel type 1.*region 100.*fuel year 2024"):
            self.fuel_properties()
        self.t["fuelsupply"][1][1][-1] = 0.4 + 2e-6
        with self.assertRaisesRegex(ValueError, "market shares"):
            self.fuel_properties()

    def test_zero_energy_content_refused_naming_the_subtype(self):
        self.t["fuelsubtype"] = (self.t["fuelsubtype"][0] + ["energyContent"],
                                 [r + [0.0 if r[0] == 12 else 43.0] for r in self.t["fuelsubtype"][1]])
        with self.assertRaisesRegex(KeyError, "fuel subtype 12"):
            self.fuel_properties()

    def test_null_energy_content_refused(self):
        # a subtype that is burned (share > 0) but has no energy content would drop out of the weighted mean unseen
        cols, rows = self.t["fuelsubtype"]
        self.t["fuelsubtype"] = (cols + ["energyContent"], [r + [None if r[0] == 12 else 43.0] for r in rows])
        self.t["fueltype"] = (["fuelTypeID", "fuelDensity"], [[1, 2800]])
        path = os.path.join(self.tmp.name, "dump.sql")
        write_dump(self.t, path)
        with self.assertRaisesRegex(KeyError, "fuel subtype 12"):
            sc = Scenario(9001, 2024, 5, 5, [Condition(0, 60.0, 50.0, None)], [0] * 24)
            running.fuel_properties(movesdb.open_dump(path), sc, 1)


class TestAlternativeFuels(RunningCase):

    def add_bin(self, fuel, eng, rates):
        """A bin for another fuel: rates is {(pp, opMode): value}; criteria rows repeat for every age group."""
        b = running.source_bin_id(fuel, eng, 20, 38)
        if fuel == 5:   # a flex-fuel class needs its usage stated; this fixture burns only E85
            self.add("fuelusagefraction", [9001, 2024, 0, 5, 5, 1.0])
        for (pp, op), v in rates.items():
            if pp == 9101:
                self.add("emissionrate", [b, pp, op, v, v])
            else:
                for ag in (3, 405, 607, 809):
                    self.add("emissionratebyage", [b, pp, op, ag, v, v])

    ELECTRIC = ClassKey(21, 20, 9, 30, 2018)

    def electric(self, ac=False, **kw):
        self.add_bin(9, 30, {(9101, 1): 1000.0, (9101, 21): -2000.0})
        self.add("temperatureadjustment", [9101, 9, 0, 1950, 2060, 0.002, 0.0003])
        if ac:
            self.add("fullacadjustment", [21, 9101, 1, 1.5], [21, 9101, 21, 1.5])
            self.add("monthgrouphour", [5, 3, 9.0, 0.0, 0.0])   # hour index 2: A/C fully active
        return self.rates(cls=self.ELECTRIC, **kw)

    def test_electric_energy_is_wall_energy_and_nothing_else(self):
        # No tailpipe: CO2 and every exhaust pollutant are zero; energy is divided by battery x charging efficiency.
        r = self.electric(tempF=100.0)[1]   # hot: no cold penalty
        self.assertAlmostEqual(r["energy_kJh"], 1000.0 / (0.9 * 0.8), places=9)
        for k in ("co2_gh", "nox_gh", "co_gh", "thc_gh", "pm25_gh", "ec_gh", "nonec_gh", "so4_gh", "h2o_gh"):
            self.assertEqual(r[k], 0.0, k)

    def test_electric_cold_penalty_only_when_heat_index_is_low(self):
        # (T-72)(A + B(T-72)) = -22 * (0.002 - 0.0066) = +0.1012 at 50 F; none once the heat index exceeds 67 F
        cold = self.electric(tempF=50.0)[1]["energy_kJh"]
        hot = self.electric(tempF=100.0, rh=60.0)[1]["energy_kJh"]
        self.assertAlmostEqual(cold, 1000.0 * 1.1012 / (0.9 * 0.8), places=9)
        self.assertAlmostEqual(hot, 1000.0 / (0.9 * 0.8), places=9)

    def test_electric_regenerative_rate_moves_toward_zero_with_penalty_and_ac(self):
        # A negative (regenerating) rate: the cold penalty shrinks it (1 - 0.1012) and A/C load is subtracted
        # from it, so both make it less negative. A positive rate gets the opposite signs.
        r = self.electric(ac=True, tempF=50.0, hour=2)
        ac = 0.5 * 0.8 * 0.5   # penetration x functioning x (fullAC - 1)
        self.assertAlmostEqual(r[1]["energy_kJh"], 1000.0 * 1.1012 * (1 + ac) / (0.9 * 0.8), places=9)
        self.assertAlmostEqual(r[21]["energy_kJh"], -2000.0 * 0.8988 * (1 - ac) / (0.9 * 0.8), places=9)

    def test_electric_without_efficiency_row_fails_loudly(self):
        # Silently skipping the division would give plausible but wrong kJ/h.
        self.t["evefficiency"][1].clear()
        with self.assertRaises(KeyError):
            self.electric(tempF=100.0)

    def test_fuel_cell_class_is_rejected(self):
        self.add_bin(9, 40, {(9101, 1): 1000.0})
        with self.assertRaisesRegex(ValueError, "fuel-cell"):
            self.rates(cls=ClassKey(21, 20, 9, 40, 2018))

    def test_electric_efficiency_depends_on_age_group(self):
        young = self.electric(tempF=100.0, year=2020)[1]["energy_kJh"]   # age 2 -> group 3: 0.5 x 0.5
        self.assertAlmostEqual(young, 1000.0 / 0.25, places=9)

    def test_high_ethanol_fuel_effects_use_e10_properties_except_rvp(self):
        # E85 is evaluated on the region's E10 properties (ETOH 10), but keeps its own RVP (6, not the E10 8.4).
        self.add_bin(5, 1, {(9101, 1): 30000.0, (301, 1): 0.2, (101, 1): 0.1, (201, 1): 0.5, (11201, 1): 0.01,
                            (11801, 1): 0.02})
        self.add("generalfuelratioexpression", [5, 101, 1950, 2060, 0, 40, 21, "0.1*RVP+0.01*ETOHVolume", "0"])
        r = self.rates(cls=ClassKey(21, 20, 5, 1, 2018))[1]
        self.assertAlmostEqual(r["thc_gh"], 0.1 * (0.1 * 6.0 + 0.01 * 10.0), places=9)

    def test_flex_fuel_class_mixes_gasoline_and_e85_by_usage(self):
        # An E85-capable vehicle burns gasoline part of the time (fictional 70/30 split): its rate is the
        # usage-weighted mix of the gasoline-bin rate (gasoline carbon) and the E85-bin rate (E85 carbon).
        self.add_bin(5, 1, {(9101, 1): 20000.0, (301, 1): 0.4, (101, 1): 0.1, (201, 1): 0.5, (11201, 1): 0.01,
                            (11801, 1): 0.02})
        self.t["fuelusagefraction"][1].clear()
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 1, 0.7], [9001, 2024, 0, 5, 5, 0.3],
                 [9001, 2024, 0, 1, 1, 1.0], [9002, 2024, 0, 5, 1, 0.1])
        flex = self.rates(cls=ClassKey(21, 20, 5, 1, 2018))[1]
        gas = self.rates(cls=ClassKey(21, 20, 1, 1, 2018))[1]
        self.t["fuelusagefraction"][1].clear()
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 5, 1.0])
        e85 = self.rates(cls=ClassKey(21, 20, 5, 1, 2018))[1]   # explicit pure-E85 usage
        for k in ("energy_kJh", "co2_gh", "nox_gh", "pm25_gh", "so4_gh"):
            self.assertAlmostEqual(flex[k], 0.7 * gas[k] + 0.3 * e85[k], places=9, msg=k)
        self.assertAlmostEqual(flex["co2_gh"], (0.7 * 30000.0 * (0.6 * 0.02 + 0.4 * 0.021 * 0.99)
                                                + 0.3 * 20000.0 * 0.015) * 44.0 / 12.0, places=6)

    FLEX = ClassKey(21, 20, 5, 1, 2018)

    def flex_world(self):
        self.add_bin(5, 1, {(9101, 1): 20000.0, (301, 1): 0.4, (101, 1): 0.1, (201, 1): 0.5, (11201, 1): 0.01,
                            (11801, 1): 0.02})
        self.t["fuelusagefraction"][1].clear()   # drop add_bin's pure-E85 row; each test states its own usage

    def pure(self, cls, **kw):
        saved = list(self.t["fuelusagefraction"][1])
        self.t["fuelusagefraction"][1][:] = [[9001, kw.pop("fuel_year", 2024), 0, 5, 5, 1.0]]
        try:
            return self.rates(cls=cls, **kw)[1]
        finally:
            self.t["fuelusagefraction"][1][:] = saved

    def test_incomplete_or_excessive_usage_is_rejected(self):
        self.flex_world()
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 1, 0.7])   # 30 % of the time unaccounted for
        with self.assertRaisesRegex(ValueError, "sums to 0.7"):
            self.rates(cls=self.FLEX)
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 5, 1.269])   # 1.969 in total
        with self.assertRaisesRegex(ValueError, "sums to 1.969"):
            self.rates(cls=self.FLEX)

    def test_listed_flex_fuel_without_rows_for_this_county_is_an_error(self):
        # The table knows fuel 5 (for another county): silently burning pure E85 here would be wrong.
        self.flex_world()
        self.add("fuelusagefraction", [9002, 2024, 0, 5, 1, 0.9], [9002, 2024, 0, 5, 5, 0.1])
        with self.assertRaisesRegex(KeyError, "no rows for fuel 5"):
            self.rates(cls=self.FLEX)

    def test_usage_is_looked_up_by_fuel_year_not_calendar_year(self):
        # Calendar year 2022 uses fuel year 2023 (year table); usage stated for 2022 must be ignored.
        self.flex_world()
        self.add("year", [2022, 2023])
        self.add("regioncounty", [100, 9001, 1, 2023])
        self.add("fuelsupply", [100, 2023, 5, 1, 0.6], [100, 2023, 5, 2, 0.4], [100, 2023, 5, 4, 1.0])
        self.add("fuelusagefraction", [9001, 2023, 0, 5, 1, 0.6], [9001, 2023, 0, 5, 5, 0.4],
                 [9001, 2022, 0, 5, 5, 1.0])
        flex = self.rates(cls=self.FLEX, year=2022)[1]
        gas = self.rates(cls=ClassKey(21, 20, 1, 1, 2018), year=2022)[1]
        e85 = self.pure(self.FLEX, year=2022, fuel_year=2023)
        self.assertAlmostEqual(flex["energy_kJh"], 0.6 * gas["energy_kJh"] + 0.4 * e85["energy_kJh"], places=9)
        self.assertNotAlmostEqual(flex["energy_kJh"], e85["energy_kJh"], places=3)

    def test_identity_usage_rows_change_nothing(self):
        before = self.rates()
        self.add("fuelusagefraction", [9001, 2024, 0, 1, 1, 1.0])
        self.assertEqual(self.rates(), before)

    def test_e85_uses_its_own_carbon_and_sulfur(self):
        self.add_bin(5, 1, {(9101, 1): 30000.0, (301, 1): 0.2, (101, 1): 0.1, (201, 1): 0.5, (11201, 1): 0.01,
                            (11801, 1): 0.02})
        r = self.rates(cls=ClassKey(21, 20, 5, 1, 2018))[1]
        self.assertAlmostEqual(r["co2_gh"], 30000.0 * 0.015 * 44.0 / 12.0, places=6)
        # sulfur 9.0 ppm (E10 region value), not the formulation's 8.0
        self.assertAlmostEqual(r["so4_gh"], 0.02 * 0.05 * (1 + 0.6 * (9.0 / 40.0 - 1)), places=12)


class TestMeteorology(unittest.TestCase):
    """running._meteorology against the published formulas, written out again here from their sources: the NWS
    (Rothfusz) heat-index regression, the Goff-Gratch (WMO form) saturation vapor pressure and the humidity ratio of
    moist air. Nothing is taken from the code under test."""

    # Rothfusz regression coefficients as published by the US National Weather Service, F and percent
    C = (-42.379, 2.04901523, 10.14333127, -0.22475541, -6.83783e-3, -5.481717e-2, 1.22874e-3, 8.5282e-4, -1.99e-6)
    KPA_PER_INHG = 3.386389

    def rothfusz(self, t, r):
        c = self.C
        return (c[0] + c[1] * t + c[2] * r + c[3] * t * r + c[4] * t * t + c[5] * r * r + c[6] * t * t * r
                + c[7] * t * r * r + c[8] * t * t * r * r)

    def goff_gratch_kpa(self, fahrenheit):
        """Saturation vapor pressure over water (WMO form of Goff and Gratch, triple point 273.16 K), in kPa."""
        t1 = 273.16
        t = (fahrenheit - 32.0) * 5.0 / 9.0 + 273.15
        log_hpa = (10.79574 * (1 - t1 / t) - 5.02800 * math.log10(t / t1)
                   + 1.50475e-4 * (1 - 10 ** (-8.2969 * (t / t1 - 1)))
                   + 0.42873e-3 * (10 ** (4.76955 * (1 - t1 / t)) - 1) + 0.78614)
        return 10 ** log_hpa / 10.0

    def test_heat_index_is_the_air_temperature_below_78_and_the_regression_from_78(self):
        # the switch is a step (the regression gives about 79.2 F at 78 F and 50 %), not a blend
        self.assertEqual(running._meteorology(77.9, 50.0, 29.92)[0], 77.9)
        self.assertEqual(running._meteorology(40.0, 100.0, 29.92)[0], 40.0)   # humidity is ignored below 78 F
        self.assertAlmostEqual(running._meteorology(78.0, 50.0, 29.92)[0], self.rothfusz(78.0, 50.0), places=9)
        self.assertGreater(running._meteorology(78.0, 50.0, 29.92)[0], 79.0)

    def test_heat_index_regression_at_several_points(self):
        for t, rh in ((80.0, 10.0), (88.0, 65.0), (95.0, 60.0), (100.0, 40.0), (92.0, 0.0)):
            self.assertLess(self.rothfusz(t, rh), 120.0, "this point must be below the cap")
            self.assertAlmostEqual(running._meteorology(t, rh, 29.92)[0], self.rothfusz(t, rh), places=9, msg=(t, rh))

    def test_heat_index_is_capped_at_120(self):
        # 105 F at 40 % is just above the cap (121.5), 104 F at 45 % and everything hotter and wetter far above it
        for t, rh in ((105.0, 40.0), (104.0, 45.0), (110.0, 90.0), (120.0, 100.0)):
            self.assertGreater(self.rothfusz(t, rh), 120.0)
            self.assertEqual(running._meteorology(t, rh, 29.92)[0], 120.0, (t, rh))
        # and just below the cap it is not touched
        self.assertAlmostEqual(running._meteorology(100.0, 45.0, 29.92)[0], self.rothfusz(100.0, 45.0), places=9)
        self.assertLess(self.rothfusz(100.0, 45.0), 120.0)

    def test_saturation_vapor_pressure_matches_goff_gratch_and_known_points(self):
        # anchors from steam tables: 0 C 0.6113 kPa (triple point 0.61166), 20 C 2.339, 100 C 101.325
        for f, kpa in ((32.0, 0.6113), (68.0, 2.339), (212.0, 101.325)):
            self.assertAlmostEqual(self.goff_gratch_kpa(f), kpa, delta=2e-3 * kpa, msg=f)
        # at rh 100 % the water mole fraction times the pressure is the saturation pressure
        inhg = 29.92
        pb = inhg * self.KPA_PER_INHG
        for f in (-20.0, 32.0, 59.0, 68.0, 90.0, 110.0):
            x = running._meteorology(f, 100.0, inhg)[2]
            self.assertAlmostEqual(x * pb, self.goff_gratch_kpa(f), delta=2e-3 * self.goff_gratch_kpa(f), msg=f)
        # and it scales with the relative humidity
        x40 = running._meteorology(90.0, 40.0, inhg)[2]
        x100 = running._meteorology(90.0, 100.0, inhg)[2]
        self.assertAlmostEqual(x40 / x100, 0.4, places=12)

    def test_specific_humidity_is_the_humidity_ratio_in_grams_per_kilogram(self):
        # w = (M_water / M_air) pv / (p - pv) = 0.62198 pv / (p - pv); the MOVES constant 621.1 g/kg is 0.14 % lower
        # than the molar-mass ratio, so the physical formula is the check to a 0.3 % band, the constant itself is
        # pinned against the mole fraction the same call returns
        inhg = 29.92
        pb = inhg * self.KPA_PER_INHG
        for f, rh in ((90.0, 40.0), (68.0, 100.0), (32.0, 50.0), (104.0, 80.0)):
            _, sh, x = running._meteorology(f, rh, inhg)
            pv = rh / 100.0 * self.goff_gratch_kpa(f)
            want = 1000.0 * (18.015 / 28.964) * pv / (pb - pv)
            self.assertAlmostEqual(sh, want, delta=3e-3 * want, msg=(f, rh))
            self.assertAlmostEqual(sh, 621.1 * x / (1.0 - x), places=9, msg=(f, rh))
        # the pressure matters: a higher barometric pressure dilutes the same vapor pressure
        self.assertLess(running._meteorology(90.0, 40.0, 30.5)[1], running._meteorology(90.0, 40.0, 24.0)[1])


class TestTemperatureAdjustment(RunningCase):
    """Step 3 for running exhaust, with invented coefficients: which formula each pollutant gets, where each one
    switches on, and which table rows apply. Mode 1 rates: gasoline NOx 0.2 x 2.0 (age group 607), diesel NOx 0.2."""

    add_bin = TestAlternativeFuels.add_bin
    NOX = 0.2 * 2.0
    DIESEL = ClassKey(21, 20, 2, 1, 2018)
    diesel_bin = False

    def terms(self, pp, fuel, a, b, lo=1950, hi=2060, reg=0):
        self.add("temperatureadjustment", [pp, fuel, reg, lo, hi, a, b])

    def diesel(self, tempF, rh=50.0):
        if not self.diesel_bin:
            bin2 = running.source_bin_id(2, 1, 20, 38)
            self.add("emissionrate", [bin2, 9101, 1, 40000.0, 40000.0])
            for ag in (3, 405, 607, 809):
                for pp, v in ((101, 0.1), (201, 0.5), (301, 0.2), (11201, 0.01), (11801, 0.02)):
                    self.add("emissionratebyage", [bin2, pp, 1, ag, v, v])
            self.add("sulfatefractions", [1, 2, 21, 1940, 2060, 0.05, 0.02, 40.0, 0.6])
            self.diesel_bin = True
        return self.rates(tempF=tempF, rh=rh, cls=self.DIESEL)[1]["nox_gh"]

    def test_gasoline_nox_is_a_quadratic_about_75_f(self):
        a, b = 0.003, 0.0002
        self.terms(301, 1, a, b)
        for t in (50.0, 74.9, 75.0, 75.1, 90.0, 100.0):
            d = t - 75.0
            self.assertAlmostEqual(self.rates(tempF=t, rh=50.0)[1]["nox_gh"], self.NOX * (1 + d * (a + d * b)),
                                   places=9, msg=t)
        self.assertEqual(self.rates(tempF=75.0)[1]["nox_gh"], self.NOX)   # nothing at the reference temperature
        # it is a NOx term: THC, which has no row, is untouched
        self.assertEqual(self.rates(tempF=50.0)[1]["thc_gh"], 0.1 * 2.0)

    def test_gasoline_nox_temperature_term_multiplies_the_humidity_factor_k(self):
        # K (CFR 86 form) is clamped to its bounds at the two extremes, so it is known exactly: dry cold air is at
        # the 2 g/kg floor, saturated hot air at the 15 g/kg ceiling; the temperature term does not replace it
        a, b, ka = 0.003, 0.0002, 0.05
        self.terms(301, 1, a, b)
        self.humidity_terms(gasoline=ka)
        for t, rh, sh in ((20.0, 5.0, 2.0), (100.0, 100.0, 15.0)):
            k = 1.0 - ka * (sh - 10.71)
            d = t - 75.0
            self.assertAlmostEqual(self.rates(tempF=t, rh=rh)[1]["nox_gh"], self.NOX * (1 + d * (a + d * b)) * k,
                                   places=9, msg=t)
        self.assertNotAlmostEqual(k, 1.0, places=2)   # the test would not see a missing K otherwise

    def test_diesel_nox_is_linear_below_77_f_and_unadjusted_above(self):
        # (77 - T) A below the switch, B is not used, and K (neutral here) is still applied
        a = 0.004
        self.terms(301, 2, a, 0.9)
        for t in (40.0, 70.0, 76.0, 76.99):
            self.assertAlmostEqual(self.diesel(t), 0.2 * (1 + (77.0 - t) * a), places=9, msg=t)
        for t in (77.0, 77.01, 78.0, 100.0):
            self.assertAlmostEqual(self.diesel(t), 0.2, places=9, msg=t)
        # K multiplies the adjusted rate: dry cold air makes the mole-fraction form 1 / (A x + B) with x at its floor
        self.humidity_terms(diesel=[5.0, 0.9])
        self.assertAlmostEqual(self.diesel(70.0, rh=1.0), 0.2 * (1 + 7.0 * a) / (5.0 * 0.003 + 0.9), places=9)

    def test_pm_exponential_starts_below_72_f(self):
        self.terms(11201, 1, 0.5, None)
        r = lambda t: self.rates(tempF=t)[1]["ec_gh"]   # noqa: E731
        self.assertAlmostEqual(r(71.0), 0.01 * 2.0 * math.exp(0.5), places=9)
        self.assertAlmostEqual(r(71.99), 0.01 * 2.0 * math.exp(0.5 * 0.01), places=9)
        self.assertEqual(r(72.0), 0.01 * 2.0)
        self.assertEqual(r(72.01), 0.01 * 2.0)

    def test_rows_apply_only_inside_their_model_year_window_inclusive(self):
        # class model year 2018: [2018, 2018] applies on both edges, one year off on either side does not
        for lo, hi, applies in ((2018, 2018, True), (2018, 2060, True), (1950, 2018, True), (2019, 2060, False),
                                (1950, 2017, False)):
            self.t["temperatureadjustment"][1].clear()
            self.terms(301, 1, 0.01, 0.0, lo=lo, hi=hi)
            want = self.NOX * (1 + (90.0 - 75.0) * 0.01) if applies else self.NOX
            self.assertAlmostEqual(self.rates(tempF=90.0)[1]["nox_gh"], want, places=9, msg=(lo, hi))

    def test_a_row_for_the_class_regclass_wins_over_the_any_class_row(self):
        self.terms(301, 1, 0.01, 0.0, reg=0)
        self.terms(301, 1, 0.02, 0.0, reg=20)
        self.terms(301, 1, 0.04, 0.0, reg=30)   # another regulatory class: never used
        self.assertAlmostEqual(self.rates(tempF=85.0)[1]["nox_gh"], self.NOX * (1 + 10.0 * 0.02), places=9)

    def test_other_fuels_rows_are_not_used(self):
        self.terms(301, 2, 0.01, 0.0)
        self.assertEqual(self.rates(tempF=85.0)[1]["nox_gh"], self.NOX)

    # -- the cold-weather battery penalty of electric classes: (T - 72)(A + B (T - 72)), floored at 0 -------------
    LIGHT = ClassKey(21, 20, 9, 30, 2018)
    HEAVY = ClassKey(42, 20, 9, 30, 2018)

    def ev(self, cls, tempF, rh=50.0, a=0.002, b=0.01):
        if not self.t["temperatureadjustment"][1]:
            self.add_bin(9, 30, {(9101, 1): 1000.0})
            self.terms(9101, 9, a, b)
            self.add("evefficiency", [9101, 42, 20, 607, 1950, 2060, 0.9, 0.8])
        return self.rates(cls=cls, tempF=tempF, rh=rh)[1]["energy_kJh"] * (0.9 * 0.8) / 1000.0

    def test_light_duty_ev_penalty_stops_when_the_heat_index_exceeds_67(self):
        # below 78 F the heat index is the air temperature, so the edge is 67 F itself; B is large enough that the
        # penalty is positive just below 72 F (-5 (0.002 - 0.05) = 0.24)
        self.assertAlmostEqual(self.ev(self.LIGHT, 67.0), 1.24, places=9)
        self.assertAlmostEqual(self.ev(self.LIGHT, 50.0), 1 + (-22.0) * (0.002 - 0.22), places=9)
        self.assertEqual(self.ev(self.LIGHT, 67.01), 1.0)
        self.assertEqual(self.ev(self.LIGHT, 80.0), 1.0)   # a hot day: the regression heat index is far above 67

    def test_heavy_duty_ev_ignores_the_heat_index_threshold(self):
        # source types from 40 on (buses, trucks) have no heat-index cutoff: the term applies as the formula says
        self.assertAlmostEqual(self.ev(self.HEAVY, 67.01), 1 + (-4.99) * (0.002 - 0.0499), places=9)
        self.assertAlmostEqual(self.ev(self.HEAVY, 82.0), 1 + 10.0 * (0.002 + 0.1), places=9)
        # at 72 F the term is exactly zero, and it never goes below it (never a bonus)
        self.assertEqual(self.ev(self.HEAVY, 72.0), 1.0)
        self.t["temperatureadjustment"][1][0][5:] = [-0.5, 0.0]
        self.assertEqual(self.ev(self.HEAVY, 82.0), 1.0)


class TestScenario(unittest.TestCase):

    def test_hour_table_must_have_24_known_conditions(self):
        with self.assertRaises(ValueError):
            Scenario(1, 2024, 5, 5, [Condition(0, 60, 50, None)], [0] * 23)
        with self.assertRaises(ValueError):
            Scenario(1, 2024, 5, 5, [Condition(0, 60, 50, None)], [0] * 23 + [7])


if __name__ == "__main__":
    unittest.main()
