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

# @file    test_start.py
# @author  Justin Stewart
# @date    2026-12-02

"""Start-exhaust chain and default soak distribution on a made-up database (every number is invented)."""
import math
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emissions.moves import movesdb, running  # noqa: E402
from emissions.moves.scenario import ClassKey, Condition, Scenario  # noqa: E402
from test_importer import importer_world  # noqa: E402
from test_running import write_dump  # noqa: E402

START_PPS = (9102, 102, 202, 302, 11202, 11802)
MODES = tuple(range(101, 109))
GROUP = 20152020   # model-year group of MY2018 for every polProcess in this world
GAS = ClassKey(21, 20, 1, 1, 2018)
FLEX = ClassKey(21, 20, 5, 1, 2018)
STA_COLS = ["fuelTypeID", "polProcessID", "modelYearGroupID", "opModeID", "tempAdjustTermA", "tempAdjustTermACV",
            "tempAdjustTermB", "tempAdjustTermBCV", "tempAdjustTermC", "tempAdjustTermCCV", "startTempEquationType"]
# base start rates per opMode index n = opMode - 100: energy kJ, then g per start for age group scale 1
ENERGY_PER_N = 1000.0
CRITERIA = {102: (0.1, 0.1), 202: (0.5, 0.5), 302: (0.2, 0.3), 11202: (0.01, 0.01), 11802: (0.02, 0.02)}
AGE_SCALE = {3: 1.0, 405: 1.5, 607: 2.0, 809: 3.0}


def soak_fractions(day, hourID, age):
    """Weekday: 101 grows by hour; weekend: 102 grows by hour (age 0); every older age has its own split."""
    if age > 0:
        f = {103: 0.3, 104: 0.7}
    elif day == 5:
        f = {101: 0.01 * hourID, 108: 1.0 - 0.01 * hourID}
    else:
        f = {102: 0.02 * hourID, 107: 1.0 - 0.02 * hourID}
    return {op: f.get(op, 0.0) for op in MODES}


def add_start_bin(t, fuel, scale=1.0):
    b = running.source_bin_id(fuel, 1, 20, 38)
    for op in MODES:
        n = op - 100
        t["emissionrate"][1].append([b, 9102, op, ENERGY_PER_N * n * scale, ENERGY_PER_N * n * scale])
        for ag, age_scale in AGE_SCALE.items():
            for pp, (v, vim) in CRITERIA.items():
                t["emissionratebyage"][1].append([b, pp, op, ag, v * n * age_scale * scale,
                                                  vim * n * age_scale * scale])


def start_world():
    """The importer test world plus start rates for the gasoline car, start sulfate fractions that differ from the
    running ones, an empty starttempadjustment and a soak distribution for source type 21."""
    t = importer_world()
    t["pollutantprocessmodelyear"][1].extend([pp, 2018, GROUP, GROUP] for pp in START_PPS)
    add_start_bin(t, 1)
    t["sulfatefractions"][1].extend([[2, 1, 21, 1940, 2060, 0.1, 0.0, 40.0, 0.6],
                                     [2, 5, 21, 1940, 2060, 0.1, 0.0, 40.0, 0.6]])
    t["starttempadjustment"] = (STA_COLS, [])
    t["agecategory"] = (["ageID", "ageGroupID"], [[a, 0] for a in range(41)])
    t["startsopmodedistribution"] = (
        ["dayID", "hourID", "sourceTypeID", "ageID", "opModeID", "opModeFraction"],
        [[day, h, 21, age, op, f] for day in (2, 5) for h in range(1, 25) for age in range(41)
         for op, f in soak_fractions(day, h, age).items()])
    return t


class StartCase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = start_world()
        self.n = 0

    def add(self, table, *rows):
        self.t[table][1].extend(rows)

    def db(self):
        # a new file per call: the chain caches per dump object
        self.n += 1
        path = os.path.join(self.tmp.name, "dump%d.sql" % self.n)
        write_dump(self.t, path)
        return movesdb.open_dump(path)

    def scenario(self, tempF=60.0, rh=50.0, year=2024, day=5):
        cond = Condition(0, tempF, rh, None)
        return Scenario(9001, year, 5, day, [cond], [0] * 24), cond

    def rates(self, tempF=60.0, rh=50.0, cls=GAS, year=2024):
        from emissions.moves import start
        sc, cond = self.scenario(tempF, rh, year)
        return start.start_rates(self.db(), sc, cls, cond, hour=16)

    def soak(self, source_type=21, day=5):
        from emissions.moves import start
        sc, _ = self.scenario(day=day)
        return start.soak_distribution(self.db(), sc, source_type)


class TestStartRates(StartCase):

    def test_start_rates_cover_every_soak_mode(self):
        # Without adjustments a start rate is the bin rate: energy from emissionRate, pollutants by age group
        # (MY2018 in 2024 is age 6, group 607, scale 2); CO2 from energy and the gasoline carbon.
        r = self.rates()
        self.assertEqual(sorted(r), list(MODES))
        self.assertEqual(set(r[101]), {"energy_kJ", "co2_g", "nox_g", "co_g", "thc_g", "pm25_g", "fuel_g", "fuel_ml"})
        self.assertAlmostEqual(r[108]["energy_kJ"], 8000.0, places=9)
        self.assertAlmostEqual(r[108]["thc_g"], 0.1 * 8 * 2.0, places=12)
        self.assertAlmostEqual(r[103]["co_g"], 0.5 * 3 * 2.0, places=12)
        per_kj = (0.6 * 0.02 * 1.0 + 0.4 * 0.021 * 0.99) * 44.0 / 12.0
        self.assertAlmostEqual(r[108]["co2_g"], 8000.0 * per_kj, places=9)
        # fuel burned per start: kJ over the share-weighted energy content (43 and 41 MJ/kg), then the density
        content = 0.6 * 43.0 + 0.4 * 41.0
        self.assertAlmostEqual(r[108]["fuel_g"], 8000.0 / content, places=9)
        self.assertAlmostEqual(r[108]["fuel_ml"], 8000.0 / content / (2800 / running.LITRES_PER_GALLON) * 1000.0,
                               places=9)

    def test_start_temperature_adjustment_additive_for_gases_multiplicative_for_pm(self):
        # MOVES adds a cold-start increment to THC/CO/NOx (independent of the base rate, so it does not scale with
        # the age group) but scales EC and non-EC PM. Gas terms are evaluated at min(T, 75); PM at min(T, 72).
        self.add("starttempadjustment",
                 [1, 102, GROUP, 108, -0.04, None, 0.3, None, -0.25, None, "LOG"],
                 [1, 302, GROUP, 108, -0.006, None, 0.0001, None, 0.0, None, "POLY"],
                 [1, 11202, GROUP, 108, 0.04, None, 1.2, None, 0.001, None, "LOG"],
                 [1, 11802, GROUP, 108, 0.04, None, 1.2, None, 0.0, None, "LOG"])
        cold = self.rates(tempF=20.0)
        x = 20.0 - 75.0
        thc_term = 0.3 * math.exp(-0.04 * x) - 0.25
        nox_term = x * (-0.006 + x * 0.0001)
        self.assertAlmostEqual(cold[108]["thc_g"], 0.1 * 8 * 2.0 + thc_term, places=12)
        self.assertAlmostEqual(cold[108]["nox_g"], 0.2 * 8 * 2.0 + nox_term, places=12)
        self.assertAlmostEqual(cold[108]["co_g"], 0.5 * 8 * 2.0, places=12)   # no row: unadjusted
        self.assertAlmostEqual(cold[101]["thc_g"], 0.1 * 1 * 2.0, places=12)  # the rows are per opMode
        # additive: a younger car (age 2, group 3, scale 1) gets the same increment on a smaller base
        younger = self.rates(tempF=20.0, year=2020)
        self.assertAlmostEqual(cold[108]["thc_g"] - younger[108]["thc_g"], 0.1 * 8 * (2.0 - 1.0), places=12)
        # multiplicative PM: base x B x exp(A (72 - T)) + C; the start sulfate split (0.1 sulfate, no water)
        ec = 0.01 * 8 * 2.0 * 1.2 * math.exp(0.04 * 52.0) + 0.001
        nonec = 0.02 * 8 * 2.0 * 1.2 * math.exp(0.04 * 52.0)
        mult = 0.6 * (1 + 0.6 * (10.0 / 40.0 - 1)) + 0.4 * (1 + 0.6 * (30.0 / 40.0 - 1))
        self.assertAlmostEqual(cold[108]["pm25_g"], ec + nonec * 0.9 + nonec * 0.1 * mult, places=12)
        # warm: POLY is 0 at 75 F and above, LOG keeps its 75 F value (B + C), PM keeps B x base + C
        warm = self.rates(tempF=90.0, rh=40.0)
        self.assertAlmostEqual(warm[108]["nox_g"], 0.2 * 8 * 2.0, places=12)
        self.assertAlmostEqual(warm[108]["thc_g"], 0.1 * 8 * 2.0 + 0.05, places=12)
        ec = 0.01 * 8 * 2.0 * 1.2 + 0.001
        nonec = 0.02 * 8 * 2.0 * 1.2
        self.assertAlmostEqual(warm[108]["pm25_g"], ec + nonec * 0.9 + nonec * 0.1 * mult, places=12)

    def test_start_energy_temperature_polynomial_not_clamped_at_75F(self):
        # Start energy (and so CO2 and fuel) follows 1 + (T - 75)(A + B (T - 75)) on both sides of 75 F.
        self.add("temperatureadjustment", [9102, 1, 0, 1950, 2060, -0.02, 0.0002])
        for tempF in (20.0, 60.0, 90.0):
            d = tempF - 75.0
            r = self.rates(tempF=tempF, rh=40.0)[108]
            self.assertAlmostEqual(r["energy_kJ"], 8000.0 * (1 + d * (-0.02 + d * 0.0002)), places=9, msg=tempF)
        hot, base = self.rates(tempF=90.0)[108], self.rates(tempF=75.0)[108]
        self.assertAlmostEqual(base["energy_kJ"], 8000.0, places=9)
        self.assertAlmostEqual(hot["co2_g"] / base["co2_g"], hot["energy_kJ"] / 8000.0, places=12)
        self.assertAlmostEqual(hot["fuel_g"] / base["fuel_g"], hot["energy_kJ"] / 8000.0, places=12)

    def test_start_has_no_humidity_factor_and_no_air_conditioning(self):
        # MOVES applies the NOx humidity factor K to processes 1, 90, 91 and A/C to every process but starts.
        self.t["noxhumidityadjust"][1][0][2] = 0.05
        self.add("fullacadjustment", [21, 9102, 108, 1.5], [21, 302, 108, 1.5])
        r = self.rates(tempF=100.0, rh=90.0)[108]
        self.assertAlmostEqual(r["nox_g"], 0.2 * 8 * 2.0, places=12)
        self.assertAlmostEqual(r["energy_kJ"], 8000.0, places=9)

    def test_ice_ev_factor_applied_before_additive_term(self):
        # The EV fleet factor (1.5 here) scales the base rate in MOVES's base rate generator, before the start
        # temperature increment is added: base x 1.5 + term, not (base + term) x 1.5.
        self.add("samplevehiclepopulation", [21, 2018, 9, 20, 0.25])
        self.add("fleetavgadjustment", [102, 2017, 2026, 1, 2.0, None])
        self.add("starttempadjustment", [1, 102, GROUP, 108, -0.04, None, 0.3, None, -0.25, None, "LOG"])
        term = 0.3 * math.exp(-0.04 * (20.0 - 75.0)) - 0.25
        r = self.rates(tempF=20.0)
        self.assertAlmostEqual(r[108]["thc_g"], 0.1 * 8 * 2.0 * 1.5 + term, places=12)
        self.assertAlmostEqual(r[108]["co_g"], 0.5 * 8 * 2.0, places=12)   # not listed: no factor

    def test_im_blend_and_rate_adjustment(self):
        # Inspected share 0.2 takes meanBaseRateIM (NOx 0.3 instead of 0.2); emissionRateAdjustment then scales.
        self.add("imcoverage", [302, 9001, 2024, 21, 1, 2010, 2020, 2, 11, "Y", 50.0])
        self.add("imfactor", [302, 2, 11, 21, 1, GROUP, 607, 0.4])
        self.add("emissionrateadjustment", [302, 21, 20, 1, 2018, 2018, 0.9])
        self.assertAlmostEqual(self.rates()[108]["nox_g"], (0.8 * 0.2 + 0.2 * 0.3) * 8 * 2.0 * 0.9, places=12)

    def test_flex_fuel_start_uses_usage_mix(self):
        # A flex-fuel car burns gasoline 70 % of the time: its start is 0.7 x the gasoline-bin start (gasoline
        # carbon and energy content) + 0.3 x the E85-bin start (E85 carbon, 30 MJ/kg, its own density).
        add_start_bin(self.t, 5, scale=0.5)
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 1, 0.7], [9001, 2024, 0, 5, 5, 0.3],
                 [9001, 2024, 0, 1, 1, 1.0])
        flex = self.rates(cls=FLEX)
        gas = self.rates(cls=GAS)
        self.t["fuelusagefraction"][1][:] = [[9001, 2024, 0, 5, 5, 1.0]]
        e85 = self.rates(cls=FLEX)
        for op in MODES:
            for k in ("energy_kJ", "co2_g", "nox_g", "co_g", "thc_g", "pm25_g", "fuel_g", "fuel_ml"):
                self.assertAlmostEqual(flex[op][k], 0.7 * gas[op][k] + 0.3 * e85[op][k], places=9, msg=(op, k))
        self.assertAlmostEqual(e85[108]["co2_g"], 4000.0 * 0.015 * 44.0 / 12.0, places=9)
        self.assertAlmostEqual(e85[108]["fuel_g"], 4000.0 / 30.0, places=9)
        self.assertNotAlmostEqual(flex[108]["co2_g"], gas[108]["co2_g"], places=3)
        # usage that does not sum to 1 is an error, as for running exhaust
        self.t["fuelusagefraction"][1][:] = [[9001, 2024, 0, 5, 1, 0.7], [9001, 2024, 0, 5, 5, 0.2]]
        with self.assertRaises(ValueError):
            self.rates(cls=FLEX)

    def test_warm_reads_the_start_rate_tables_once_for_all_classes(self):
        # Each scan of a rate table parses the whole dump table (seconds on the real database), so a per-class scan
        # made a fleet import take hours. After warm, no class (a flex-fuel one burns two fuels' bins) may rescan,
        # the rates must be those of a cold chain, and a class warm cannot place (no model-year group for 2019)
        # must not stop the others: start_rates raises for it later, naming it.
        from emissions.moves import start
        add_start_bin(self.t, 5, scale=0.5)
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 1, 0.7], [9001, 2024, 0, 5, 5, 0.3],
                 [9001, 2024, 0, 1, 1, 1.0])
        sc, cond = self.scenario()
        cold = {c: start.start_rates(self.db(), sc, c, cond, hour=16) for c in (GAS, FLEX)}
        db = self.db()
        orphan = ClassKey(21, 20, 1, 1, 2019)
        RATE_TABLES = ("emissionrate", "emissionratebyage")
        scans = []
        rows = db.rows

        def counting(table):
            scans.append(table)
            return rows(table)
        with mock.patch.object(db, "rows", counting):
            start.warm(db, sc, [orphan, FLEX])   # FLEX's gasoline share needs the gasoline bin that GAS uses
            self.assertEqual(sorted(t for t in scans if t in RATE_TABLES), list(RATE_TABLES))
            del scans[:]
            for c in (GAS, FLEX):
                self.assertEqual(start.start_rates(db, sc, c, cond, hour=16), cold[c], c.name())
            self.assertEqual([t for t in scans if t in RATE_TABLES], [])
        with self.assertRaisesRegex(KeyError, "2019"):
            start.start_rates(db, sc, orphan, cond, hour=16)

    def test_electric_class_has_no_start_emissions(self):
        # MOVES has no start energy for electric vehicles and its electric start pollutant rates are 0.
        r = self.rates(cls=ClassKey(21, 20, 9, 30, 2018))
        self.assertEqual(sorted(r), list(MODES))
        for op in MODES:
            self.assertEqual(set(r[op].values()), {0.0}, op)

    def test_model_year_after_calendar_year_refused(self):
        # A vehicle built after the scenario's year has no MOVES age; the error names the class.
        self.add("pollutantprocessmodelyear", *[[pp, 2025, GROUP, GROUP] for pp in START_PPS])
        with self.assertRaisesRegex(ValueError, "21_20_1_1_2025"):
            self.rates(cls=ClassKey(21, 20, 1, 1, 2025))

    def test_missing_start_rate_row_raises(self):
        # A hole in the rate tables must not silently become a zero start.
        self.t["emissionratebyage"][1][:] = [r for r in self.t["emissionratebyage"][1]
                                             if not (r[1] == 302 and r[2] == 105 and r[3] == 607)]
        with self.assertRaisesRegex(KeyError, "302.*105.*607"):
            self.rates()
        self.t = start_world()
        self.t["emissionrate"][1][:] = [r for r in self.t["emissionrate"][1] if not (r[1] == 9102 and r[2] == 103)]
        with self.assertRaisesRegex(KeyError, "9102.*103"):
            self.rates()


class TestSoakDistribution(StartCase):

    def test_soak_fractions_sum_to_one_per_hour(self):
        # hour index h is MOVES hourID h + 1; the day type picks the weekday (5) or weekend (2) rows
        weekday = self.soak()
        self.assertEqual(sorted(weekday), list(range(24)))
        for h, fractions in weekday.items():
            self.assertEqual(sorted(fractions), list(MODES))
            self.assertAlmostEqual(sum(fractions.values()), 1.0, places=12, msg=h)
            self.assertAlmostEqual(fractions[101], 0.01 * (h + 1), places=12)
        weekend = self.soak(day=2)
        self.assertAlmostEqual(weekend[16][102], 0.02 * 17, places=12)
        self.assertEqual(weekend[16][101], 0.0)
        # a distribution that does not sum to 1 is refused rather than silently scaling the expected start
        for r in self.t["startsopmodedistribution"][1]:
            if r[0] == 5 and r[1] == 6 and r[3] == 0 and r[4] == 101:
                r[5] += 0.1
        with self.assertRaisesRegex(ValueError, "hour"):
            self.soak()

    def test_soak_distribution_uses_moves_first_age_row(self):
        # MOVES (outside project scale) drops ageID when it copies the table, keeping the first age row in key
        # order: age 0 here, although the older ages hold another split. The vehicle's age plays no part.
        dist = self.soak()
        expected = soak_fractions(5, 17, 0)
        for op in MODES:
            self.assertAlmostEqual(dist[16][op], expected[op], places=12, msg=op)
        # without age 0 rows the lowest age present (1) is the first row in key order
        self.t["startsopmodedistribution"][1][:] = [r for r in self.t["startsopmodedistribution"][1] if r[3] != 0]
        dist = self.soak()
        self.assertAlmostEqual(dist[16][103], 0.3, places=12)
        self.assertAlmostEqual(dist[16][101], 0.0, places=12)
        # a source type the table does not cover is an error, not an empty distribution
        with self.assertRaisesRegex(KeyError, "source type 52"):
            self.soak(source_type=52)

    def test_soak_distribution_reads_the_table_once_per_day_type(self):
        # the real table has about two million rows: one scan per source type cost seconds each in a fleet import
        from emissions.moves import start
        sc, _ = self.scenario()
        db = self.db()
        scans = []
        rows = db.rows

        def counting(table):
            scans.append(table)
            return rows(table)
        with mock.patch.object(db, "rows", counting):
            self.assertEqual(start.soak_distribution(db, sc, 21), self.soak())
            with self.assertRaisesRegex(KeyError, "source type 52"):
                start.soak_distribution(db, sc, 52)
        self.assertEqual(scans.count("startsopmodedistribution"), 1)


if __name__ == "__main__":
    unittest.main()
