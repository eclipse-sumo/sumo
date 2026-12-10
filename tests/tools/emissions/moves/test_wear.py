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

# @file    test_wear.py
# @author  Justin Stewart
# @date    2026-12-04

"""Brake and tire wear rates and PM10/PM2.5 ratios on a made-up database (every number is invented)."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emissions.moves import movesdb, running  # noqa: E402
from emissions.moves.scenario import ClassKey, Condition, Scenario  # noqa: E402
from test_running import write_dump  # noqa: E402

BRAKE, TIRE = 11609, 11710
GROUP = 20152020   # model-year group of MY2018 (short group 38)
OLD_GROUP = 20012010   # model-year group of MY2010 (short group 9)
BRAKE_MODES = (0, 1, 11, 21, 33, 501)   # the modes that have a brake row in this world
TIRE_MODES = tuple(range(400, 417))
GAS = ClassKey(21, 20, 1, 1, 2018)
EV = ClassKey(21, 20, 9, 30, 2018)
FLEX = ClassKey(21, 20, 5, 1, 2018)
TRUCK = ClassKey(21, 30, 1, 1, 2018)   # same fuel and model year, another regClass: another source bin
# PM10/PM2.5 ratios: polProcess -> [(sourceType, fuel, min MY, max MY, ratio)]
RATIOS = {10001: [(21, 1, 1940, 2060, 1.2), (21, 5, 1940, 2060, 1.2), (21, 9, 1940, 2060, 1.25),
                  (52, 1, 1940, 2060, 1.4)],
          10002: [(21, 1, 1940, 2060, 1.3), (21, 5, 1940, 2060, 1.3), (21, 9, 1940, 2060, 1.35),
                  (52, 1, 1940, 2060, 1.5)],
          10609: [(21, 1, 1940, 2010, 7.0), (21, 1, 2011, 2060, 3.0), (21, 5, 1940, 2060, 3.0),
                  (21, 9, 1940, 2060, 2.0), (52, 1, 1940, 2060, 4.0)],
          10710: [(21, 1, 1940, 2060, 5.0), (21, 5, 1940, 2060, 5.0), (21, 9, 1940, 2060, 5.5),
                  (52, 1, 1940, 2060, 6.0)]}


def brake_rate(op, scale=1.0):
    """g/h of brake PM2.5 in an opMode: 0.01 x (1 + opMode), so every mode (501 too) has its own value."""
    return 0.01 * (1 + op) * scale


def tire_rate(op, scale=1.0):
    """g/h of tire PM2.5 in speed band op: 0.002 x (band - 399)."""
    return 0.002 * (op - 399) * scale


def add_wear_bins(t, fuel, engTech=1, regClass=20, short=38, scale=1.0):
    """Brake rows in the bin of the class's model-year group, tire rows in the model-year-group-0 bin (MOVES keys tire
    wear by fuel, engine technology and regClass only). meanBaseRateIM differs, so the I/M blend shows."""
    b = running.source_bin_id(fuel, engTech, regClass, short)
    t["emissionrate"][1].extend([b, BRAKE, op, brake_rate(op, scale), 2 * brake_rate(op, scale)] for op in BRAKE_MODES)
    b0 = running.source_bin_id(fuel, engTech, regClass, 0)
    if not any(r[0] == b0 and r[1] == TIRE for r in t["emissionrate"][1]):
        t["emissionrate"][1].extend([b0, TIRE, op, tire_rate(op, scale), tire_rate(op, scale)] for op in TIRE_MODES)


def add_wear_tables(t):
    """Wear rates for the gasoline car (its MY2010 sibling 3x brake, its regClass 30 twin 1.5x), the EV (0.5x: its own
    bins) and the E85 part of the flex-fuel car (2x), the wear model-year groups, and the PM10/PM2.5 ratios."""
    t["pollutantprocessmodelyear"][1].extend([[BRAKE, 2018, GROUP, GROUP], [TIRE, 2018, 0, 0],
                                              [BRAKE, 2010, OLD_GROUP, OLD_GROUP], [TIRE, 2010, 0, 0]])
    t["modelyeargroup"][1].extend([[0, 0], [OLD_GROUP, 9]])
    t["agegroup"][1].append([1014])   # the MY2010 car is 14 years old in 2024
    add_wear_bins(t, 1)
    add_wear_bins(t, 1, short=9, scale=3.0)
    add_wear_bins(t, 1, regClass=30, scale=1.5)
    add_wear_bins(t, 9, engTech=30, scale=0.5)
    add_wear_bins(t, 5, scale=2.0)
    t["pm10emissionratio"] = (["polProcessID", "sourceTypeID", "fuelTypeID", "PM10PM25Ratio", "PM10PM25RatioCV",
                               "minModelYearID", "maxModelYearID"],
                              [[pp, st, fuel, ratio, None, lo, hi] for pp, rows in RATIOS.items()
                               for st, fuel, lo, hi, ratio in rows])
    return t


def wear_world():
    """test_start's world (the importer world plus starts) plus the wear tables."""
    from test_start import start_world   # test_start imports test_importer, which imports this module
    return add_wear_tables(start_world())


class WearCase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = wear_world()
        self.n = 0

    def add(self, table, *rows):
        self.t[table][1].extend(rows)

    def db(self):
        # a new file per call: the chain caches per dump object
        self.n += 1
        path = os.path.join(self.tmp.name, "dump%d.sql" % self.n)
        write_dump(self.t, path)
        return movesdb.open_dump(path)

    def scenario(self, tempF=60.0, rh=50.0, year=2024, im=True):
        cond = Condition(0, tempF, rh, None)
        return Scenario(9001, year, 5, 5, [cond], [0] * 24, im), cond

    def rates(self, cls=GAS, tempF=60.0, im=True):
        from emissions.moves import wear
        sc, cond = self.scenario(tempF=tempF, im=im)
        return wear.wear_rates(self.db(), sc, cls, cond, hour=16)


class TestWearRates(WearCase):

    def test_brake_rates_by_opmode_and_source_bin(self):
        # The C++ helper looks a brake rate up by the running mode of the second, or 501 when the vehicle stands
        # still: every running mode and 501 must be there. Modes without a MOVES brake row (12-16, 22-30, 35-40) are 0,
        # as in MOVES, where they carry no brake wear; the others are the rate of the class's own source bin.
        r = self.rates()
        self.assertEqual(sorted(r), ["brake", "tire"])
        self.assertEqual(sorted(r["brake"]), sorted(running.RUN_MODES + (501,)))
        for op in running.RUN_MODES + (501,):
            want = brake_rate(op) if op in BRAKE_MODES else 0.0
            self.assertAlmostEqual(r["brake"][op], want, places=12, msg=op)
        self.assertNotEqual(r["brake"][501], r["brake"][1])   # standing still is not idling for brakes
        # same fuel and model year, regClass 30: its own bin (1.5x), not the regClass 20 bin
        truck = self.rates(cls=TRUCK)
        self.assertAlmostEqual(truck["brake"][21], brake_rate(21, 1.5), places=12)
        self.assertAlmostEqual(truck["tire"][405], tire_rate(405, 1.5), places=12)
        # a class whose source bin has no brake rows at all is an error naming it, not a zero brake rate
        self.t["emissionrate"][1][:] = [r for r in self.t["emissionrate"][1]
                                        if not (r[1] == BRAKE and r[0] == running.source_bin_id(1, 1, 30, 38))]
        with self.assertRaisesRegex(KeyError, "21_30_1_1_2018"):
            self.rates(cls=TRUCK)

    def test_ev_brake_rates_are_the_ev_bins(self):
        # An EV has no exhaust but does wear its brakes and tires: MOVES keys these by the EV's own source bins
        # (fuel 9, engTech 30), here half the gasoline car's rates.
        r = self.rates(cls=EV)
        for op in BRAKE_MODES:
            self.assertAlmostEqual(r["brake"][op], brake_rate(op, 0.5), places=12, msg=op)
        for op in TIRE_MODES:
            self.assertAlmostEqual(r["tire"][op], tire_rate(op, 0.5), places=12, msg=op)
        self.assertGreater(r["brake"][501], 0.0)

    def test_tire_rates_for_all_17_bands(self):
        # Tire wear is by speed band 400 (standing) to 416; the rows sit in the model-year-group-0 bin, so an older
        # car (MY2010, another brake bin) has the same tire rates as the MY2018 car.
        r = self.rates()
        self.assertEqual(sorted(r["tire"]), list(TIRE_MODES))
        for op in TIRE_MODES:
            self.assertAlmostEqual(r["tire"][op], tire_rate(op), places=12, msg=op)
        old = self.rates(cls=ClassKey(21, 20, 1, 1, 2010))
        self.assertEqual(old["tire"], r["tire"])
        self.assertAlmostEqual(old["brake"][0], brake_rate(0, 3.0), places=12)
        # a missing band must not silently become 0 g/h
        self.t["emissionrate"][1][:] = [r for r in self.t["emissionrate"][1] if not (r[1] == TIRE and r[2] == 409)]
        with self.assertRaisesRegex(KeyError, "409.*21_20_1_1_2018"):
            self.rates()

    def test_flex_fuel_wear_uses_usage_mix(self):
        # MOVES maps the equipped fuel onto the fuels burned for every process, wear included: a flex-fuel car that
        # burns gasoline 70 % of the time has 0.7 x the gasoline bin's wear + 0.3 x the E85 bin's (2x here).
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 1, 0.7], [9001, 2024, 0, 5, 5, 0.3],
                 [9001, 2024, 0, 1, 1, 1.0])
        r = self.rates(cls=FLEX)
        self.assertAlmostEqual(r["brake"][33], 0.7 * brake_rate(33) + 0.3 * brake_rate(33, 2.0), places=12)
        self.assertAlmostEqual(r["tire"][416], 0.7 * tire_rate(416) + 0.3 * tire_rate(416, 2.0), places=12)

    def test_fuel_usage_of_another_model_year_group_is_refused(self):
        # MOVES joins fuelusagefraction to each wear source bin by the bin's own model-year group; the importer uses
        # the energy polProcess's group, so a non-zero group row would make wear deviate silently: refuse, name class.
        from emissions.moves import wear
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 1, 0.7], [9001, 2024, 0, 5, 5, 0.3],
                 [9001, 2024, 2010, 5, 1, 1.0])
        sc, cond = self.scenario()
        with self.assertRaisesRegex(ValueError, "21_20_5_1_2018.*model-year group"):
            wear.wear_rates(self.db(), sc, FLEX, cond, hour=16)
        with self.assertRaisesRegex(ValueError, "21_20_5_1_2018.*model-year group"):
            wear.pm10_ratios(self.db(), FLEX, sc)

    def test_wear_rows_in_emissionratebyage_are_refused(self):
        # The wear chain reads emissionrate only (the default databases have no wear rows by age). A database with a
        # by-age brake row for the class's bin would have it ignored without a word: refuse, naming class and process.
        from emissions.moves import wear
        sc, cond = self.scenario()
        brake_bin = wear._bins(running._data(self.db()), GAS)[BRAKE]
        self.add("emissionratebyage", [brake_bin, BRAKE, 1, 3, 0.5, 0.5])
        with self.assertRaisesRegex(ValueError, r"21_20_1_1_2018.*emissionratebyage.*polProcess 11609"):
            wear.wear_rates(self.db(), sc, GAS, cond, hour=16)

    def test_wear_takes_the_moves_adjustment_tables(self):
        # MOVES runs wear through the same base rate calculator as running exhaust: whatever its tables hold for the
        # wear polProcesses applies (the default databases hold none). Temperature 1 + (T - 75)(A + B (T - 75)) without
        # the NOx humidity factor, then the I/M blend (share 0.2 takes meanBaseRateIM, 2x), then emissionRateAdjustment.
        self.add("temperatureadjustment", [BRAKE, 1, 0, 1950, 2060, -0.01, 0.0])
        self.add("imcoverage", [BRAKE, 9001, 2024, 21, 1, 2010, 2020, 2, 11, "Y", 50.0])
        self.add("imfactor", [BRAKE, 2, 11, 21, 1, GROUP, 607, 0.4])
        self.add("emissionrateadjustment", [TIRE, 21, 20, 1, 2018, 2018, 0.9])
        r = self.rates(tempF=55.0)
        temperature = 1 + (55.0 - 75.0) * -0.01
        self.assertAlmostEqual(r["brake"][21], brake_rate(21) * temperature * (0.8 + 0.2 * 2), places=12)
        self.assertAlmostEqual(r["tire"][410], tire_rate(410) * 0.9, places=12)
        self.assertAlmostEqual(self.rates(tempF=55.0, im=False)["brake"][21], brake_rate(21) * temperature, places=12)

    def test_warm_reads_wear_tables_once(self):
        # Every class reads the same rate and ratio tables: a scan per class made phase 2's fleet import take hours.
        # After warm, no class (a flex-fuel one burns two fuels' bins) may rescan, the results must be those of a cold
        # chain, and a class warm cannot place (no model-year group for 2019) must not stop the others: wear_rates
        # raises for it later, naming it.
        from emissions.moves import wear
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 1, 0.7], [9001, 2024, 0, 5, 5, 0.3],
                 [9001, 2024, 0, 1, 1, 1.0])
        sc, cond = self.scenario()
        classes = (GAS, FLEX, EV, TRUCK)
        cold = {c: (wear.wear_rates(self.db(), sc, c, cond, hour=16), wear.pm10_ratios(self.db(), c, sc))
                for c in classes}
        db = self.db()
        orphan = ClassKey(21, 20, 1, 1, 2019)
        TABLES = ("emissionrate", "emissionratebyage", "pm10emissionratio")
        scans = []
        rows = db.rows

        def counting(table):
            scans.append(table)
            return rows(table)
        with mock.patch.object(db, "rows", counting):
            wear.warm(db, sc, [orphan, FLEX, EV, TRUCK])   # FLEX's gasoline share needs the bins GAS uses
            # emissionratebyage once for the by-age refusal (shared with running.warm's scan in an import)
            self.assertEqual(sorted(t for t in scans if t in TABLES),
                             ["emissionrate", "emissionratebyage", "pm10emissionratio"])
            del scans[:]
            for c in classes:
                self.assertEqual((wear.wear_rates(db, sc, c, cond, hour=16), wear.pm10_ratios(db, c, sc)), cold[c],
                                 c.name())
            self.assertEqual([t for t in scans if t in TABLES], [])
        with self.assertRaisesRegex(KeyError, "2019"):
            wear.wear_rates(db, sc, orphan, cond, hour=16)

    def test_missing_brake_row_in_a_moves_brake_mode_raises(self):
        # MOVES has a brake rate in these modes: a hole is a broken database, not 0 g/h (other modes have none: 0)
        bin_ = running.source_bin_id(1, 1, 20, 38)
        for op in (0, 1, 11, 21, 33, 501):
            with self.subTest(opMode=op):
                self.t = wear_world()
                rows = self.t["emissionrate"][1]
                rows[:] = [r for r in rows if not (r[0] == bin_ and r[1] == BRAKE and r[2] == op)]
                with self.assertRaisesRegex(KeyError, r"opMode %d.*%s" % (op, GAS.name())):
                    self.rates()
        self.t = wear_world()
        self.assertEqual(self.rates()["brake"][12], 0.0)


class TestPM10Ratios(WearCase):

    def ratios(self, cls, sc=None):
        from emissions.moves import wear
        return wear.pm10_ratios(self.db(), cls, sc)

    def test_pm10_ratio_by_source_type_fuel_and_model_year(self):
        # MOVES multiplies PM2.5 by pm10emissionratio.PM10PM25Ratio of the polProcess (10001 running and 10002 start
        # exhaust, 10609 brake, 10710 tire), matched on source type, fuel and the model-year range.
        self.assertEqual(self.ratios(GAS), {"exhaust_running": 1.2, "exhaust_start": 1.3, "brake": 3.0, "tire": 5.0})
        self.assertEqual(self.ratios(ClassKey(21, 20, 1, 1, 2010))["brake"], 7.0)   # the 1940-2010 brake row
        self.assertEqual(self.ratios(EV), {"exhaust_running": 1.25, "exhaust_start": 1.35, "brake": 2.0, "tire": 5.5})
        self.assertEqual(self.ratios(ClassKey(52, 20, 1, 1, 2018))["tire"], 6.0)   # another source type

    def test_missing_pm10_ratio_names_the_class(self):
        # No fallback: a class without a row would otherwise get PM10 = PM2.5 or 0 without anyone noticing.
        with self.assertRaisesRegex(ValueError, "10001.*21_20_2_1_2018"):   # no diesel rows at all
            self.ratios(ClassKey(21, 20, 2, 1, 2018))
        self.t["pm10emissionratio"][1][:] = [r for r in self.t["pm10emissionratio"][1]
                                             if not (r[0] == 10609 and r[5] == 2011)]
        with self.assertRaisesRegex(ValueError, "10609.*21_20_1_1_2018"):
            self.ratios(GAS)

    def test_flex_fuel_ratio_is_that_of_the_fuels_burned(self):
        # MOVES applies the ratio of the fuel actually burned to each part of a flex-fuel car's PM2.5. One ratio per
        # class can stand for that only while the burned fuels share it; otherwise the import must refuse.
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 1, 0.7], [9001, 2024, 0, 5, 5, 0.3])
        sc, _ = self.scenario()
        self.assertEqual(self.ratios(FLEX, sc)["brake"], 3.0)
        for r in self.t["pm10emissionratio"][1]:
            if r[0] == 10609 and r[2] == 5:
                r[3] = 3.5
        with self.assertRaisesRegex(ValueError, "21_20_5_1_2018"):
            self.ratios(FLEX, sc)


if __name__ == "__main__":
    unittest.main()
