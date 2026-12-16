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

# @file    test_importer.py
# @author  Justin Stewart
# @date    2026-11-20

import contextlib
import csv
import hashlib
import io
import os
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emissions.moves import importer, movesdb, running  # noqa: E402
from emissions.moves.scenario import ClassKey, Condition, Scenario  # noqa: E402
from test_running import world, write_dump  # noqa: E402

CLS = "21_20_1_1_2018"


def importer_world():
    """test_running's made-up county plus what the data directory needs: physics, fuel energy and density."""
    t = world()
    cols, rows = t["fuelsubtype"]
    energy = {10: 43.0, 12: 41.0, 20: 42.0, 51: 30.0}
    t["fuelsubtype"] = (cols + ["energyContent"], [r + [energy[r[0]]] for r in rows])
    t["fueltype"] = (["fuelTypeID", "fuelDensity"], [[1, 2800], [2, 3200], [5, 2900], [9, None]])
    t["sourceusetypephysics"] = (
        ["sourceTypeID", "regClassID", "beginModelYearID", "endModelYearID", "rollingTermA", "rotatingTermB",
         "dragTermC", "sourceMass", "fixedMassFactor"],
        [[21, 20, 1950, 2009, 0.5, 0.01, 0.002, 2.0, 2.0], [21, 20, 2010, 2060, 0.25, 0.02, 0.004, 1.5, 1.6]])
    t["monthgrouphour"] = (t["monthgrouphour"][0], [[5, h, -6.0, 0.1, 0.0] for h in range(1, 25)])
    # the county's zone and its default meteorology: 55 F and 60 % for hourID 1-12, 85 F and 35 % for 13-24
    t["zone"] = (["zoneID", "countyID", "startAllocFactor"], [[90010, 9001, 1.0]])
    t["zonemonthhour"] = (["monthID", "zoneID", "hourID", "temperature", "relHumidity"],
                          [[5, 90010, h, 55.0 if h <= 12 else 85.0, 60.0 if h <= 12 else 35.0]
                           for h in range(1, 25)])
    return t


def starts_world():
    """importer_world plus the start and wear tables the data directory now needs (test_start's made-up start rates,
    test_wear's wear rates and PM10 ratios)."""
    from test_wear import wear_world   # test_wear uses test_start, which imports this module: not at module level
    return wear_world()


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = importer.main(list(args))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.reader(f))


class ImporterCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dump = os.path.join(self.tmp.name, "movesdb20260729.sql")
        write_dump(starts_world(), self.dump)
        self.out = os.path.join(self.tmp.name, "out")
        self.conditions = os.path.join(self.tmp.name, "cond.csv")
        with open(self.conditions, "w") as f:
            f.write("hour,tempF,rh\n")
            for h in range(24):
                f.write("%d,%s\n" % (h, "90,40" if h == 16 else "60,50"))
        self.classes = os.path.join(self.tmp.name, "classes.txt")
        with open(self.classes, "w") as f:
            f.write("# one class\n%s\n\n" % CLS)

    def args(self, dump=None, **over):
        a = {"--dump": dump or self.dump, "--county": "9001", "--year": "2024", "--month": "5",
             "--day-type": "weekday", "--conditions": self.conditions, "--classes": self.classes,
             "--out": self.out}
        a.update(over)
        return [x for kv in a.items() for x in kv if x is not None]

    def file(self, name):
        return os.path.join(self.out, name)


class TestImport(ImporterCase):

    def test_writes_all_files_with_headers(self):
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 0, err)
        headers = {"metadata.csv": ["key", "value"], "conditions.csv": ["hour", "condition"],
                   "condition_values.csv": ["condition", "tempF", "rh", "pressure_inhg", "ac_hour"],
                   "physics.csv": ["class", "A", "B", "C", "mass", "fixedMassFactor"],
                   "running.csv": ["class", "condition", "opMode", "energy_kJh", "co2_gh", "nox_gh", "co_gh",
                                   "thc_gh", "pm25_gh", "fuel_gh", "fuel_mlh"],
                   "starts.csv": ["class", "condition", "opMode", "energy_kJ", "co2_g", "nox_g", "co_g", "thc_g",
                                  "pm25_g", "fuel_g", "fuel_ml"],
                   "soak.csv": ["sourceType", "hour", "opMode", "fraction"],
                   "wear.csv": ["class", "condition", "process", "opMode", "pm25_gh"],
                   "pm10.csv": ["class", "exhaust_running", "exhaust_start", "brake", "tire", "hotelling_200",
                                "hotelling_201", "hotelling_203"],
                   "hotelling.csv": ["class", "condition", "opMode", "energy_kJh", "co2_gh", "nox_gh", "co_gh",
                                     "thc_gh", "pm25_gh", "fuel_gh", "fuel_mlh"],
                   "hotelling_mix.csv": ["class", "opMode", "fraction"]}
        for name, header in headers.items():
            self.assertEqual(read_csv(self.file(name))[0], header, name)
        # fuel mass and volume are written per mode: there is no per-class energy content or density table
        self.assertFalse(os.path.exists(self.file("fuel.csv")))
        meta = dict(read_csv(self.file("metadata.csv"))[1:])
        self.assertEqual(meta["db_sha256"], sha(self.dump))
        self.assertEqual((meta["county"], meta["year"], meta["month"], meta["day_type"]),
                         ("9001", "2024", "5", "weekday"))
        self.assertEqual(meta["moves_version"], "MOVES6.0.0")
        self.assertEqual(meta["start_tables"], "1")
        self.assertEqual(meta["wear_tables"], "1")
        self.assertEqual(meta["hotelling_tables"], "1")
        self.assertIn("first hour", meta["ac_hour_rule"])
        for key in ("db_name", "tool_version", "created"):
            self.assertTrue(meta[key], key)

    def test_zero_energy_content_names_the_class(self):
        # energyContent 0 would divide every fuel mass by zero: the failure must name the class, not trace back
        t = starts_world()
        for row in t["fuelsubtype"][1]:
            if row[1] == 1:   # both gasoline subtypes
                row[-1] = 0.0
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.args())
        self.assertNotEqual(code, 0)
        self.assertIn(CLS, err)
        self.assertNotIn("Traceback", err)

    def test_overlapping_physics_rows_refused(self):
        # a model year in two physics rows has no single road load: taking the first would be a silent guess
        t = starts_world()
        t["sourceusetypephysics"][1].append([21, 20, 2015, 2030, 0.3, 0.03, 0.003, 1.0, 1.0])
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.args())
        self.assertNotEqual(code, 0)
        self.assertIn(CLS, err)
        self.assertIn("2010-2060", err)
        self.assertIn("2015-2030", err)

    def test_datadir_has_start_tables(self):
        # a start needs a rate per soak mode and condition, and the default mix of soak modes to weight them: both
        # must be complete, or the model would silently drop starts of some hour or condition
        t = starts_world()
        t["temperatureadjustment"][1].append([9102, 1, 0, 1950, 2060, -0.02, 0.0002])   # start energy follows T
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 0, err)
        starts = read_csv(self.file("starts.csv"))[1:]
        self.assertEqual(len(starts), 8 * 2)   # 8 soak modes x 2 conditions (60 F, and 90 F at hour 16)
        for cond in ("0", "1"):
            self.assertEqual([int(r[2]) for r in starts if r[1] == cond], list(range(101, 109)))
        self.assertTrue(all(r[0] == CLS and all(r[3:]) for r in starts))   # fuel_ml is set: gasoline has a density
        # the hot condition's rates use its own weather: energy has a temperature term, so the two blocks differ
        self.assertNotEqual([r[3:] for r in starts if r[1] == "0"], [r[3:] for r in starts if r[1] == "1"])
        soak = read_csv(self.file("soak.csv"))[1:]
        self.assertEqual({int(r[0]) for r in soak}, {21})   # only the source types of the imported classes
        self.assertEqual({int(r[1]) for r in soak}, set(range(24)))
        for hour in range(24):
            rows = [r for r in soak if int(r[1]) == hour]
            self.assertEqual([int(r[2]) for r in rows], list(range(101, 109)))
            self.assertAlmostEqual(sum(float(r[3]) for r in rows), 1.0, places=9, msg=hour)

    def test_wear_tables_written_with_exact_headers(self):
        # The C++ helper looks up a brake rate for every running mode and 501 and a tire rate for every band 400-416,
        # per class and condition: a missing row would be a load error, so every one is written (0 where MOVES has no
        # brake rate). The values are the wear chain's, and pm10.csv holds the class's four PM10/PM2.5 ratios.
        from emissions.moves import wear
        from test_wear import BRAKE_MODES
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 0, err)
        rows = read_csv(self.file("wear.csv"))
        self.assertEqual(rows[0], ["class", "condition", "process", "opMode", "pm25_gh"])
        brake_modes = sorted(running.RUN_MODES + (501,))
        for cond in ("0", "1"):
            block = [r for r in rows[1:] if r[1] == cond]
            self.assertEqual([(r[0], r[2], int(r[3])) for r in block],
                             [(CLS, "brake", op) for op in brake_modes] + [(CLS, "tire", op) for op in range(400, 417)])
        self.assertEqual(len(rows), 1 + 2 * (24 + 17))
        db = movesdb.open_dump(self.dump)
        sc = Scenario(9001, 2024, 5, 5, [Condition(0, 60, 50), Condition(1, 90, 40)],
                      [1 if h == 16 else 0 for h in range(24)])
        want = wear.wear_rates(db, sc, ClassKey.parse(CLS), sc.conditions[1], hour=16)
        got = {(r[2], int(r[3])): float(r[4]) for r in rows[1:] if r[1] == "1"}
        self.assertEqual(got, {(p, op): v for p in ("brake", "tire") for op, v in want[p].items()})
        self.assertEqual({op for (p, op), v in got.items() if p == "brake" and v > 0}, set(BRAKE_MODES))
        self.assertEqual(read_csv(self.file("pm10.csv")),
                         [["class", "exhaust_running", "exhaust_start", "brake", "tire", "hotelling_200",
                           "hotelling_201", "hotelling_203"],
                          [CLS, "1.2", "1.3", "3.0", "5.0", "", "", ""]])

    def truck_import(self, t, *classes):
        write_dump(t, self.dump)
        with open(self.classes, "w") as f:
            f.write("".join(c + "\n" for c in classes))
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 0, err)

    def test_hotelling_tables_exact_headers(self):
        # The C++ helper weights the hotelling rates of opModes 200, 201 and 203 by the class's mix for every hour's
        # condition: each hotelling class needs a full block per condition (a missing row would be a load error) in
        # running.csv's quantities, and its mix of all four opModes (204, engine off, completes the hour). The values
        # are the hotelling chain's at the condition's A/C hour, and pm10.csv carries the hotelling PM10 ratios.
        from emissions.moves import hotelling
        from test_hotelling import TRUCK, truck_world
        t = truck_world()
        t["temperatureadjustment"][1].append([190, 2, 0, 1950, 2060, 0.01, 0.0])   # so 60 F and 90 F differ
        self.truck_import(t, TRUCK.name())
        rows = read_csv(self.file("hotelling.csv"))
        self.assertEqual(rows[0], ["class", "condition", "opMode", "energy_kJh", "co2_gh", "nox_gh", "co_gh",
                                   "thc_gh", "pm25_gh", "fuel_gh", "fuel_mlh"])
        self.assertEqual([(r[0], r[1], r[2]) for r in rows[1:]],
                         [(TRUCK.name(), cond, op) for cond in ("0", "1") for op in ("200", "201", "203")])
        db = movesdb.open_dump(self.dump)
        sc = Scenario(9001, 2024, 5, 5, [Condition(0, 60, 50), Condition(1, 90, 40)],
                      [1 if h == 16 else 0 for h in range(24)])
        want = hotelling.hotelling_rates(db, sc, TRUCK, sc.conditions[1], hour=16)
        for r in rows[1:]:
            if r[1] == "1":
                self.assertEqual(r[3:], [repr(want[int(r[2])][k]) for k in rows[0][3:]], r[2])
        self.assertNotEqual([r[3:] for r in rows[1:4]], [r[3:] for r in rows[4:]])   # 60 F and 90 F differ
        self.assertEqual(read_csv(self.file("hotelling_mix.csv")),
                         [["class", "opMode", "fraction"], [TRUCK.name(), "200", "0.5"], [TRUCK.name(), "201", "0.25"],
                          [TRUCK.name(), "203", "0.05"], [TRUCK.name(), "204", "0.2"]])
        self.assertEqual(read_csv(self.file("pm10.csv"))[1][5:], ["1.08", "1.09", "1.09"])

    def test_only_source_type_62_gets_hotelling_rows(self):
        # MOVES hotels long-haul trucks (source type 62) only, and only those whose fuel has mix rows: a gasoline truck
        # (no gasoline rows), and a car even when its fuel has rows, get no hotelling rows, no mix and no hotelling PM10
        # ratios (empty cells); SUMO reads "no mix" as "not a hotelling class".
        from test_hotelling import GAS_TRUCK, TRUCK, hotelling_mix_rows, truck_world
        self.truck_import(truck_world(), CLS, TRUCK.name(), GAS_TRUCK.name())
        self.assertEqual({r[0] for r in read_csv(self.file("hotelling.csv"))[1:]}, {TRUCK.name()})
        self.assertEqual({r[0] for r in read_csv(self.file("hotelling_mix.csv"))[1:]}, {TRUCK.name()})
        pm10 = {r[0]: r[5:] for r in read_csv(self.file("pm10.csv"))[1:]}
        self.assertEqual(pm10, {CLS: ["", "", ""], GAS_TRUCK.name(): ["", "", ""],
                                TRUCK.name(): ["1.08", "1.09", "1.09"]})
        t = truck_world()   # now gasoline hotels too, at least for trucks
        t["hotellingactivitydistribution"][1].extend(
            hotelling_mix_rows(990000, 1, [(1950, 2060, {200: 0.8, 201: 0.0, 203: 0.0, 204: 0.2})]))
        self.truck_import(t, CLS, TRUCK.name())
        self.assertEqual({r[0] for r in read_csv(self.file("hotelling.csv"))[1:]}, {TRUCK.name()})
        self.assertEqual({r[0] for r in read_csv(self.file("hotelling_mix.csv"))[1:]}, {TRUCK.name()})

    def test_class_without_pm10_ratio_is_named_once(self):
        # PM10 has no fallback ratio: the import names the class (once) and writes nothing
        t = starts_world()
        t["pm10emissionratio"][1][:] = [r for r in t["pm10emissionratio"][1] if not (r[0] == 10609 and r[2] == 1)]
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 1, err)
        self.assertIn("10609", err)
        self.assertEqual(err.count(CLS), 1, err)
        self.assertFalse(os.path.exists(self.file("wear.csv")))

    def test_start_rates_are_those_of_the_chain_at_the_condition_hour(self):
        from emissions.moves import start
        t = starts_world()
        t["temperatureadjustment"][1].append([9102, 1, 0, 1950, 2060, -0.02, 0.0002])
        write_dump(t, self.dump)
        run_cli(*self.args())
        db = movesdb.open_dump(self.dump)
        sc = Scenario(9001, 2024, 5, 5, [Condition(0, 60, 50), Condition(1, 90, 40)],
                      [1 if h == 16 else 0 for h in range(24)])
        want = start.start_rates(db, sc, ClassKey.parse(CLS), sc.conditions[1], hour=16)
        got = {int(r[2]): r for r in read_csv(self.file("starts.csv"))[1:] if r[1] == "1"}
        for op in range(101, 109):
            self.assertEqual([float(v) for v in got[op][3:]], [want[op][k] for k in want[op]], op)

    def test_weekend_soak_uses_weekend_rows(self):
        # the soak mix differs by day type in MOVES; a weekend directory must carry the weekend mix
        mixes = {}
        for day in ("weekday", "weekend"):
            out = os.path.join(self.tmp.name, "out_" + day)
            code, _, err = run_cli(*self.args(**{"--day-type": day, "--out": out}))
            self.assertEqual(code, 0, err)
            mixes[day] = {(r[1], r[2]): float(r[3]) for r in read_csv(os.path.join(out, "soak.csv"))[1:]}
        self.assertAlmostEqual(mixes["weekday"][("16", "101")], 0.17)   # test_start's weekday: 101 grows by hour
        self.assertAlmostEqual(mixes["weekend"][("16", "102")], 0.34)   # weekend: 102 grows by hour
        self.assertEqual(mixes["weekday"][("16", "102")], 0.0)

    def test_class_without_start_rates_is_named_in_the_error(self):
        # engTech 2 has the running rows of the gasoline car but no start (process 2) rows, so only the start chain
        # can fail: the import must name that class (after the start prefetch of every class in one scan), keep
        # quiet about the class beside it that has both, and write nothing
        broken = "21_20_1_2_2018"
        with open(self.classes, "w") as f:
            f.write("%s\n%s\n" % (CLS, broken))
        t = starts_world()
        b2 = running.source_bin_id(1, 2, 20, 38)
        for table in ("emissionrate", "emissionratebyage"):
            t[table][1].extend([b2] + r[1:] for r in list(t[table][1]) if r[0] == running.source_bin_id(1, 1, 20, 38)
                               and r[1] % 100 == 1)
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 1, err)
        self.assertIn("no emissionrate row for polProcess 9102", err)   # the start chain's error, not running's
        self.assertIn(broken, err)
        self.assertEqual(err.count(broken), 1, err)   # the message names the class: no "class X: ... (X)"
        self.assertNotIn(CLS, err)
        self.assertFalse(os.path.exists(self.file("starts.csv")))

    def test_model_year_after_the_calendar_year_is_refused_naming_the_class(self):
        code, _, err = run_cli(*self.args(**{"--year": "2020"}))
        self.assertEqual(code, 0, err)   # 2018 <= 2020
        with open(self.classes, "w") as f:
            f.write("21_20_1_1_2018\n")
        t = starts_world()
        t["year"][1].append([2016, 2024])
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.args(**{"--year": "2016", "--out": self.out + "2"}))
        self.assertEqual(code, 1)
        self.assertIn(CLS, err)

    def test_source_type_without_soak_rows_is_named_once(self):
        # the soak failure is about a source type, so it must not read as a class ("class source type 21")
        t = starts_world()
        t["startsopmodedistribution"][1][:] = [r for r in t["startsopmodedistribution"][1] if r[2] != 21]
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 1)
        self.assertIn("source type 21", err)
        self.assertNotIn("class source type", err)
        self.assertEqual(err.count("source type 21"), 1, err)

    def test_weekend_day_type_is_recorded_in_the_metadata(self):
        # the day type is only a label for the rates, but a weekend directory must not claim to be a weekday one
        for day in ("weekday", "weekend"):
            out = os.path.join(self.tmp.name, "out_" + day)
            code, _, err = run_cli(*self.args(**{"--day-type": day, "--out": out}))
            self.assertEqual(code, 0, err)
            self.assertEqual(dict(read_csv(os.path.join(out, "metadata.csv"))[1:])["day_type"], day)

    def test_hour_mapping_has_24_rows(self):
        run_cli(*self.args())
        rows = read_csv(self.file("conditions.csv"))[1:]
        self.assertEqual([r[0] for r in rows], [str(h) for h in range(24)])
        # equal weather shares one condition; hour 16 is the only different one
        self.assertEqual(len({r[1] for r in rows}), 2)
        self.assertNotEqual(rows[16][1], rows[0][1])
        values = {r[0]: r for r in read_csv(self.file("condition_values.csv"))[1:]}
        self.assertEqual(len(values), 2)
        # the A/C terms are evaluated at the first hour mapped to each condition, and that is recorded
        self.assertEqual(values[rows[0][1]][4], "0")
        self.assertEqual(values[rows[16][1]][4], "16")
        self.assertEqual(values[rows[16][1]][1:3], ["90.0", "40.0"])

    def test_rates_match_running_chain_for_each_condition(self):
        # the data dir is only worth anything if its numbers are the chain's numbers at the recorded A/C hour
        from emissions.moves import running
        run_cli(*self.args())
        db = movesdb.open_dump(self.dump)
        cond = Condition(1, 90.0, 40.0, None)
        sc = Scenario(9001, 2024, 5, 5, [cond], [1] * 24)
        want = running.running_rates(db, sc, ClassKey.parse(CLS), cond, hour=16)
        rows = [r for r in read_csv(self.file("running.csv"))[1:] if r[1] == "1"]
        self.assertEqual(len(rows), len(want))
        for r in rows:
            self.assertAlmostEqual(float(r[3]), want[int(r[2])]["energy_kJh"], places=9)
            self.assertAlmostEqual(float(r[5]), want[int(r[2])]["nox_gh"], places=12)

    def test_physics_row_picked_by_model_year_range(self):
        run_cli(*self.args())
        row = read_csv(self.file("physics.csv"))[1]
        self.assertEqual(row, [CLS, "0.25", "0.02", "0.004", "1.5", "1.6"])   # 2018 is in 2010-2060
        with open(self.classes, "w") as f:
            f.write("21_20_1_1_2018\n")
        t = starts_world()
        t["sourceusetypephysics"][1][1][2] = 2020   # no row covers 2018 any more
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 1)
        self.assertIn(CLS, err)

    def running_rows(self, cls, condition="0"):
        rows = read_csv(self.file("running.csv"))
        head = rows[0]
        return {int(r[2]): dict(zip(head, r)) for r in rows[1:] if r[0] == cls and r[1] == condition}

    def test_fuel_columns_are_energy_over_share_weighted_content_and_density(self):
        run_cli(*self.args())
        content = 0.6 * 43.0 + 0.4 * 41.0   # E0 60 %, E10 40 % of the supply, MJ/kg
        density = 2800 / 3.785411784        # MOVES stores g/gal, the data dir g/l
        rows = self.running_rows(CLS)
        self.assertTrue(rows)
        for op, r in rows.items():
            grams = float(r["energy_kJh"]) / content   # kJ/h over MJ/kg is g/h
            self.assertAlmostEqual(float(r["fuel_gh"]), grams, places=9, msg=op)
            self.assertAlmostEqual(float(r["fuel_mlh"]), grams / density * 1000.0, places=6, msg=op)

    def test_flex_fuel_mass_weights_each_burned_fuel_by_its_own_content_and_density(self):
        # A flex-fuel class burns gasoline 70 % and E85 30 % of the time (fictional): its energy is the usage mix, but
        # the fuel mass must divide each part by the energy content of the fuel actually burned. Dividing the mix by
        # E85's content alone (the old behavior) overstates the mass by a third.
        from test_start import add_start_bin
        t = starts_world()
        add_start_bin(t, 5, scale=0.5)
        b = running.source_bin_id(5, 1, 20, 38)
        for pp, v in ((9101, 20000.0), (301, 0.4), (101, 0.1), (201, 0.5), (11201, 0.01), (11801, 0.02)):
            if pp == 9101:
                t["emissionrate"][1].append([b, pp, 1, v, v])
            else:
                t["emissionratebyage"][1].extend([b, pp, 1, ag, v, v] for ag in (3, 405, 607, 809))
        t["fuelusagefraction"][1].extend([[9001, 2024, 0, 5, 1, 0.7], [9001, 2024, 0, 5, 5, 0.3]])
        write_dump(t, self.dump)
        flex = "21_20_5_1_2018"
        with open(self.classes, "w") as f:
            f.write("%s\n%s\n" % (CLS, flex))
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 0, err)
        gas, mix = self.running_rows(CLS)[1], self.running_rows(flex)[1]
        gas_energy, mix_energy = float(gas["energy_kJh"]), float(mix["energy_kJh"])
        e85_energy = (mix_energy - 0.7 * gas_energy) / 0.3
        gas_content, e85_content = 0.6 * 43.0 + 0.4 * 41.0, 30.0
        grams = 0.7 * gas_energy / gas_content + 0.3 * e85_energy / e85_content
        self.assertAlmostEqual(float(mix["fuel_gh"]), grams, places=6)
        self.assertGreater(abs(float(mix["fuel_gh"]) - mix_energy / e85_content) / grams, 0.2)
        liters = (0.7 * gas_energy / gas_content / (2800 / 3.785411784)
                  + 0.3 * e85_energy / e85_content / (2900 / 3.785411784))
        self.assertAlmostEqual(float(mix["fuel_mlh"]), liters * 1000.0, places=6)

    def test_electricity_has_zero_fuel_and_a_missing_density_leaves_the_volume_empty(self):
        t = starts_world()
        write_dump(t, self.dump)
        db = movesdb.open_dump(self.dump)
        sc = Scenario(9001, 2024, 5, 5, [Condition(0, 60, 50)], [0] * 24)
        self.assertEqual(running.fuel_properties(db, sc, 1), (0.6 * 43.0 + 0.4 * 41.0, 2800 / 3.785411784))
        t["fueltype"][1][0][1] = None   # a fuel without a density, as CNG in MOVES
        write_dump(t, self.dump)
        content, density = running.fuel_properties(movesdb.open_dump(self.dump), sc, 1)
        self.assertIsNone(density)
        self.assertAlmostEqual(content, 42.2)

    def test_merged_hours_must_share_ac_terms(self):
        # hours with equal weather share one condition, and the condition's A/C terms are taken from its first hour:
        # that is only right if every merged hour has the same terms
        t = starts_world()
        t["monthgrouphour"][1][2][2] = -5.0   # hourID 3 (hour 2) differs
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 1)
        self.assertIn("A/C", err)
        self.assertIn("hours 0 and 2", err)
        self.assertFalse(os.path.exists(self.file("running.csv")))
        # the same difference is harmless when the weather differs: the hours are not merged
        with open(self.conditions, "w") as f:
            f.write("hour,tempF,rh\n" + "".join("%d,%s\n" % (h, "90,40" if h == 2 else "60,50") for h in range(24)))
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 0, err)

    def test_conditions_need_all_24_hours(self):
        with open(self.conditions, "w") as f:
            f.write("hour,tempF,rh\n" + "".join("%d,60,50\n" % h for h in range(23)))
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 1)
        self.assertIn("23", err)
        self.assertFalse(os.path.exists(self.file("running.csv")))

    def test_classes_absent_from_db_fail_with_names(self):
        with open(self.classes, "w") as f:
            f.write("%s\n21_20_1_1_2019\n21_20_2_1_2018\n" % CLS)
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 1)
        self.assertIn("21_20_1_1_2019", err)
        self.assertIn("21_20_2_1_2018", err)
        self.assertFalse(os.path.exists(self.file("running.csv")))   # nothing half-written

    def test_failure_list_is_capped_at_ten_classes(self):
        # a class list with the wrong model years would otherwise print one line per class, hundreds of them
        with open(self.classes, "w") as f:
            f.write("".join("21_20_1_1_%d\n" % y for y in range(2030, 2044)))
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 1)
        self.assertIn("21_20_1_1_2039", err)           # the tenth, in order
        self.assertNotIn("21_20_1_1_2040", err)
        self.assertIn("and 4 more classes failed", err)

    def test_county_year_month_are_checked_before_any_class(self):
        # every class here would fail too: the scenario is what is wrong, and the error must say so
        with open(self.classes, "w") as f:
            f.write("21_20_1_1_2030\n")
        for flag, value, word in (("--county", "1234", "county"), ("--year", "2031", "year"),
                                  ("--month", "7", "month")):
            code, _, err = run_cli(*self.args(**{flag: value}))
            self.assertEqual(code, 1, flag)
            self.assertIn("%s %s is not in the dump" % (word, value), err)
            self.assertNotIn("class", err)
            self.assertFalse(os.path.exists(self.file("running.csv")))

    def test_weather_values_are_range_checked(self):
        def run_with(rows):
            with open(self.conditions, "w") as f:
                f.write("hour,tempF,rh,pressure_inhg\n" + "".join(
                    "%d,%s\n" % (h, rows(h)) for h in range(24)))
            return run_cli(*self.args())
        for text, want in (("nan,50,", "not a finite"), ("60,inf,", "not a finite"), ("60,50,nan", "not a finite"),
                           ("-61,50,", "tempF"), ("131,50,", "tempF"), ("60,101,", "rh 101"), ("60,-1,", "rh -1"),
                           ("60,50,29.9e3", "pressure_inhg"), ("60,50,0", "pressure_inhg")):
            code, _, err = run_with(lambda h, t=text: t)
            self.assertEqual(code, 1, text)
            self.assertIn(want, err, text)
            self.assertIn("hour 0", err)
            self.assertFalse(os.path.exists(self.file("running.csv")), text)
        # the edges themselves are fine
        for text in ("-60,100,15", "130,100,32.5"):
            code, _, err = run_with(lambda h, t=text: t)
            self.assertEqual(code, 0, err)
        code, _, err = run_with(lambda h: "60,50,29.9")
        self.assertEqual(code, 0, err)

    def test_relative_humidity_as_fraction_is_refused_with_a_hint(self):
        # 0.5 is a valid percent, but a whole day at or below 1 % is a fraction written by mistake
        with open(self.conditions, "w") as f:
            f.write("hour,tempF,rh\n" + "".join("%d,60,0.5\n" % h for h in range(24)))
        code, _, err = run_cli(*self.args())
        self.assertEqual(code, 1)
        self.assertIn("fraction", err)
        self.assertIn("written as 50", err)
        # one dry hour among normal ones is real weather
        with open(self.conditions, "w") as f:
            f.write("hour,tempF,rh\n" + "".join("%d,60,%s\n" % (h, "0.5" if h == 3 else "50") for h in range(24)))
        self.assertEqual(run_cli(*self.args())[0], 0)

    def test_unreadable_dumps_give_clean_errors(self):
        notzip = os.path.join(self.tmp.name, "bad.zip")
        with open(notzip, "wb") as f:
            f.write(b"this is not a zip file")
        code, _, err = run_cli(*self.args(dump=notzip))
        self.assertEqual((code, "not a usable zip" in err, "Traceback" in err), (1, True, False), err)
        # a dump without the county table (an unrelated or cut-down dump): KeyError inside the reader
        t = starts_world()
        del t["county"]
        nocounty = os.path.join(self.tmp.name, "movesdb20260730.sql")
        write_dump(t, nocounty)
        code, _, err = run_cli(*self.args(dump=nocounty))
        self.assertEqual((code, "no table county" in err, "Traceback" in err), (1, True, False), err)
        # an encrypted zip makes zipfile raise RuntimeError
        with mock.patch.object(movesdb, "open_dump", side_effect=RuntimeError("File is encrypted, password required")):
            code, _, err = run_cli(*self.args())
        self.assertEqual((code, "password required" in err), (1, True), err)

    def test_fleet_file_supplies_class_names(self):
        fleet = os.path.join(self.tmp.name, "fleet.csv")
        with open(fleet, "w") as f:
            f.write("# the importer ignores the weights\n%s,0.75\n%s,0.25\n" % (CLS, CLS))
        a = self.args()
        i = a.index("--classes")
        code, _, err = run_cli(*(a[:i] + ["--fleet", fleet] + a[i + 2:]))
        self.assertEqual(code, 0, err)
        self.assertEqual(len(read_csv(self.file("physics.csv"))), 2)   # header + one deduplicated class

    def test_moves5_and_moves6_mini_dumps_both_import(self):
        old = os.path.join(self.tmp.name, "movesdb20241112.sql")
        write_dump(starts_world(), old)
        zipped = os.path.join(self.tmp.name, "zipped.zip")
        with zipfile.ZipFile(zipped, "w") as zf:
            zf.write(old, "movesdb20241112.sql")
        for dump, version in ((old, "MOVES5.0.x"), (zipped, "MOVES5.0.x"), (self.dump, "MOVES6.0.0")):
            out = os.path.join(self.tmp.name, "o_" + os.path.basename(dump))
            code, _, err = run_cli(*self.args(dump=dump, **{"--out": out}))
            self.assertEqual(code, 0, err)
            meta = dict(read_csv(os.path.join(out, "metadata.csv"))[1:])
            self.assertEqual(meta["moves_version"], version)
            self.assertEqual(meta["db_sha256"], sha(dump))


class TestDefaultWeather(ImporterCase):
    """--default-weather takes the hourly weather of the county's zone from the dump instead of a CSV: a shipped data
    set can then be rebuilt by one command from the database alone, with the weather MOVES itself would use."""

    def default_args(self, **over):
        a = dict(zip(self.args()[::2], self.args()[1::2]))
        del a["--conditions"]
        a.update(over)
        return [x for kv in a.items() for x in kv if x is not None] + ["--default-weather"]

    def test_writes_the_zones_hourly_weather_with_hourid_1_as_hour_0(self):
        code, _, err = run_cli(*self.default_args())
        self.assertEqual(code, 0, err)
        self.assertEqual(read_csv(self.file("conditions.csv"))[1:],
                         [[str(h), "0" if h < 12 else "1"] for h in range(24)])
        # the barometric pressure stays empty, as in a CSV without that column: the county's default applies
        self.assertEqual(read_csv(self.file("condition_values.csv"))[1:],
                         [["0", "55.0", "60.0", "", "0"], ["1", "85.0", "35.0", "", "12"]])

    def test_same_data_directory_as_the_equivalent_csv(self):
        with open(self.conditions, "w") as f:
            f.write("hour,tempF,rh\n" + "".join("%d,%s\n" % (h, "55,60" if h < 12 else "85,35") for h in range(24)))
        self.assertEqual(run_cli(*self.args())[0], 0)
        csv_run = {n: read_csv(self.file(n)) for n in ("conditions.csv", "condition_values.csv", "running.csv")}
        self.assertEqual(run_cli(*self.default_args())[0], 0)
        for name, rows in csv_run.items():
            self.assertEqual(read_csv(self.file(name)), rows, name)

    def test_metadata_records_that_the_weather_is_moves_default_meteorology(self):
        self.assertEqual(run_cli(*self.default_args())[0], 0)
        meta = dict(read_csv(self.file("metadata.csv"))[1:])
        self.assertIn("default meteorology", meta["weather"])
        # a CSV run does not claim it
        self.assertEqual(run_cli(*self.args())[0], 0)
        self.assertNotIn("weather", dict(read_csv(self.file("metadata.csv"))[1:]))

    def test_exactly_one_of_conditions_and_default_weather(self):
        for args in (self.args() + ["--default-weather"], self.default_args()[:-1]):
            code, _, err = run_cli(*args)
            self.assertNotEqual(code, 0)
            self.assertIn("--conditions", err)
            self.assertIn("--default-weather", err)

    def test_county_month_without_rows_is_refused_naming_both(self):
        t = starts_world()
        t["zonemonthhour"] = (t["zonemonthhour"][0], [])
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.default_args())
        self.assertEqual(code, 1)
        self.assertIn("county 9001", err)
        self.assertIn("month 5", err)
        self.assertFalse(os.path.exists(self.file("running.csv")))

    def test_county_without_a_zone_is_refused(self):
        t = starts_world()
        t["zone"] = (t["zone"][0], [[90020, 9002, 1.0]])
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.default_args())
        self.assertEqual(code, 1)
        self.assertIn("county 9001", err)

    def test_incomplete_hours_are_refused(self):
        t = starts_world()
        t["zonemonthhour"] = (t["zonemonthhour"][0], t["zonemonthhour"][1][:23])
        write_dump(t, self.dump)
        code, _, err = run_cli(*self.default_args())
        self.assertEqual(code, 1)
        self.assertIn("24 hours", err)


class TestDownload(ImporterCase):

    def test_missing_license_flag_exits_2(self):
        dl = os.path.join(self.tmp.name, "dl")
        with mock.patch("urllib.request.urlopen") as urlopen:
            code, out, err = run_cli("--download-tag", "MOVES6.0.0", "--download-dir", dl)
        self.assertEqual(code, 2)
        self.assertIn("License.txt", out + err)
        urlopen.assert_not_called()   # no consent, no network
        self.assertFalse(os.path.exists(dl))

    def test_download_url_and_location(self):
        dl = os.path.join(self.tmp.name, "dl")
        with mock.patch("urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value = io.BytesIO(b"zipbytes")
            path = importer.download("MOVES5.0.1", dl)
        self.assertEqual(urlopen.call_args[0][0],
                         "https://github.com/USEPA/EPA_MOVES_Model/raw/MOVES5.0.1/database/Setup/movesdb20241112.zip")
        self.assertEqual(path, os.path.join(dl, "movesdb20241112.zip"))
        with open(path, "rb") as f:
            self.assertEqual(f.read(), b"zipbytes")
        self.assertEqual(os.listdir(dl), ["movesdb20241112.zip"])


if __name__ == "__main__":
    unittest.main()
