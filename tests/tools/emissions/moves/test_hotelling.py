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

# @file    test_hotelling.py
# @author  Justin Stewart
# @date    2026-12-05

"""Hotelling rates and mixes of long-haul trucks on a made-up database (every number is invented)."""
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

GROUP = 20152020   # model-year group of MY2018 (short group 38) in this world
# regClass 20 so that the world's regulatory class and the gasoline car's running, start and wear bins serve the truck
TRUCK = ClassKey(62, 20, 2, 1, 2018)
GAS_TRUCK = ClassKey(62, 20, 1, 1, 2018)
EV_TRUCK = ClassKey(62, 20, 9, 30, 2018)
# base rates per hour in one hotelling opMode of the diesel truck's bin: energy kJ/h, THC, CO, NOx, EC, non-EC g/h
HOTEL = {200: {9190: 90000.0, 190: 2.0, 290: 30.0, 390: 40.0, 11290: 0.01, 11890: 0.02},
         201: {9191: 40000.0, 191: 1.0, 291: 10.0, 391: 20.0, 11291: 0.1, 11891: 0.4},
         203: {9191: 12000.0}}   # shore power: energy only, as in MOVES
EV_HOTEL = {200: {9190: 5000.0}, 201: {9191: 6000.0}, 203: {9191: 7000.0}}
HOTEL_PPS = sorted({pp for rates in HOTEL.values() for pp in rates})
# hotellingactivitydistribution of the national zone: fuel -> [(first MY, last MY, {opMode: fraction})]
MIX = {2: [(1950, 2009, {200: 0.7, 201: 0.1, 203: 0.0, 204: 0.2}),
           (2010, 2060, {200: 0.5, 201: 0.25, 203: 0.05, 204: 0.2})],
       9: [(1950, 2060, {200: 0.0, 201: 0.0, 203: 0.75, 204: 0.25})]}
DIESEL_CONTENT, DIESEL_DENSITY = 42.0, 3200 / 3.785411784   # MJ/kg of subtype 20; g/l from g/gal
CO2_PER_KJ = 0.03 * 1.0 * 44.0 / 12.0                       # carbon content x oxidation of subtype 20


def clone(t, table, where, change):
    """Append to table a copy of every row matching where ({column: value}) with the columns of change replaced."""
    cols, rows = t[table]
    new = []
    for r in rows:
        row = dict(zip(cols, r))
        if all(row[c] == v for c, v in where.items()):
            row.update(change)
            new.append([row[c] for c in cols])
    rows.extend(new)


def hotelling_mix_rows(zone, fuel, ranges):
    return [[zone, fuel, lo, hi, op, f] for lo, hi, mix in ranges for op, f in mix.items()]


def add_hotelling_tables(t):
    """Hotelling rates for the diesel and the electric truck, their model-year groups, the hotelling sulfate fractions
    (not the running ones, so the process split shows), PM10 ratios and the national hotelling mix."""
    t["pollutantprocessmodelyear"][1].extend([pp, 2018, GROUP, GROUP] for pp in HOTEL_PPS)
    for fuel, eng, rates in ((2, 1, HOTEL), (9, 30, EV_HOTEL)):
        b = running.source_bin_id(fuel, eng, 20, 38)
        # MOVES6 leaves meanBaseRateIM NULL for diesel THC, CO and NOx at 200
        t["emissionrate"][1].extend([b, pp, op, v, None if pp in (190, 290, 390) else v]
                                    for op, values in rates.items() for pp, v in values.items())
    t["sulfatefractions"][1].extend([[90, 2, 62, 1940, 2060, 0.3, 0.1, 30.0, 0.5],    # sulfur 15 of 30: x0.75
                                     [91, 2, 62, 1940, 2060, 0.1, 0.0, 15.0, 0.5]])   # sulfur 15 of 15: x1
    t["pm10emissionratio"][1].extend([[10090, 62, 2, 1.08, None, 1940, 2060], [10091, 62, 2, 1.09, None, 1940, 2060],
                                      [10090, 62, 9, 1.11, None, 1940, 2060], [10091, 62, 9, 1.12, None, 1940, 2060]])
    t["hotellingactivitydistribution"] = (
        ["zoneID", "fuelTypeID", "beginModelYearID", "endModelYearID", "opModeID", "opModeFraction"],
        [row for fuel, ranges in MIX.items() for row in hotelling_mix_rows(990000, fuel, ranges)])
    return t


def truck_world():
    """test_wear's world (importer, starts, wear) plus a diesel long-haul truck (source type 62) that takes the gasoline
    car's running, start and wear rates in its own diesel bins and the car's source-type rows, plus the hotelling
    tables."""
    from test_wear import wear_world   # test_wear imports test_importer, which imports this module
    t = wear_world()
    for table in ("emissionrate", "emissionratebyage"):
        for short in (38, 0):
            clone(t, table, {"sourceBinID": running.source_bin_id(1, 1, 20, short)},
                  {"sourceBinID": running.source_bin_id(2, 1, 20, short)})
    for table in ("sourceusetypephysics", "sourcetypemodelyear", "sourcetypeage", "sourcetypeyear",
                  "sourcetypeagedistribution", "startsopmodedistribution"):
        clone(t, table, {"sourceTypeID": 21}, {"sourceTypeID": 62})
    for table in ("sulfatefractions", "pm10emissionratio"):
        clone(t, table, {"sourceTypeID": 21, "fuelTypeID": 1}, {"sourceTypeID": 62, "fuelTypeID": 2})
        clone(t, table, {"sourceTypeID": 21, "fuelTypeID": 1}, {"sourceTypeID": 62})
    return add_hotelling_tables(t)


class HotellingCase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = truck_world()
        self.n = 0

    def add(self, table, *rows):
        self.t[table][1].extend(rows)

    def db(self):
        # a new file per call: the chain caches per dump object
        self.n += 1
        path = os.path.join(self.tmp.name, "dump%d.sql" % self.n)
        write_dump(self.t, path)
        return movesdb.open_dump(path)

    def scenario(self, tempF=60.0, rh=50.0, year=2024, im=True, county=9001):
        cond = Condition(0, tempF, rh, None)
        return Scenario(county, year, 5, 5, [cond], [0] * 24, im), cond

    def rates(self, cls=TRUCK, tempF=60.0, rh=50.0, db=None):
        from emissions.moves import hotelling
        sc, cond = self.scenario(tempF=tempF, rh=rh)
        return hotelling.hotelling_rates(db or self.db(), sc, cls, cond, hour=16)

    def mix(self, cls=TRUCK, county=9001):
        from emissions.moves import hotelling
        sc, _ = self.scenario(county=county)
        return hotelling.hotelling_mix(self.db(), cls, sc)


class TestHotellingRates(HotellingCase):

    def test_hotelling_rates_by_opmode(self):
        # The C++ helper weights a rate per hotelling opMode by the class's mix, so each of 200 (extended idle, process
        # 90), 201 (APU, process 91) and 203 (shore power, process 91) must carry its own bin rates in running.csv's
        # quantities. Here every adjustment is neutral, so each is the bin rate, PM2.5 speciated with the sulfate
        # fractions of its own process. Shore power is grid electricity: MOVES computes no CO2 from it and no fuel
        # burns, and the pollutants it has no rows for are 0, as MOVES emits nothing there.
        r = self.rates()
        self.assertEqual(sorted(r), [200, 201, 203])
        keys = ["co2_gh", "co_gh", "energy_kJh", "fuel_gh", "fuel_mlh", "nox_gh", "pm25_gh", "thc_gh"]
        for op in (200, 201):
            pps = {pp // 100: pp for pp in HOTEL[op]}
            base = HOTEL[op]
            want = {"energy_kJh": base[pps[91]], "thc_gh": base[pps[1]], "co_gh": base[pps[2]],
                    "nox_gh": base[pps[3]], "co2_gh": base[pps[91]] * CO2_PER_KJ,
                    "fuel_gh": base[pps[91]] / DIESEL_CONTENT,
                    "fuel_mlh": base[pps[91]] / DIESEL_CONTENT / DIESEL_DENSITY * 1000.0}
            # 90: sulfate 0.3 x 0.75, water 0.1 x 0.75, the rest 1 - 0.3 - 0.1; 91: sulfate 0.1, the rest 0.9
            share = (0.6 + 0.4 * 0.75) if op == 200 else 1.0
            want["pm25_gh"] = base[pps[112]] + base[pps[118]] * share
            self.assertEqual(sorted(r[op]), keys, op)
            for k, v in want.items():
                self.assertAlmostEqual(r[op][k], v, places=9, msg=(op, k))
        self.assertNotAlmostEqual(r[200]["pm25_gh"], HOTEL[200][11290] + HOTEL[200][11890], places=6)
        self.assertEqual(r[203], {"energy_kJh": 12000.0, "co2_gh": 0.0, "nox_gh": 0.0, "co_gh": 0.0, "thc_gh": 0.0,
                                  "pm25_gh": 0.0, "fuel_gh": 0.0, "fuel_mlh": 0.0})

    def test_hotelling_temperature_and_humidity_follow_moves_for_processes_90_and_91(self):
        # MOVES's base rate calculator takes 1 + (T - 75)(A + B (T - 75)) for every hotelling pollutant: the exp() PM
        # form of running exhaust is for processes 1 and 2 only. NOx keeps the diesel form (77 - T) A and the humidity
        # factor K for processes 90 and 91 as for running.
        self.add("temperatureadjustment", [11890, 2, 0, 1950, 2060, -0.01, 0.0], [391, 2, 0, 1950, 2060, 0.01, 0.0])
        self.t["noxhumidityadjust"][1][1] = [2, "CFR 1065", 10.0, 1.0, 0.003, 0.03]
        r = self.rates(tempF=20.0, rh=60.0)
        self.assertAlmostEqual(r[200]["pm25_gh"], 0.01 + 0.02 * (1 + (20.0 - 75.0) * -0.01) * (0.6 + 0.3), places=12)
        db = self.db()
        sc, cond = self.scenario(tempF=20.0, rh=60.0)
        k = running._Chain(running._data(db), sc, TRUCK, cond, 16).k
        self.assertNotAlmostEqual(k, 1.0, places=3)
        self.assertAlmostEqual(r[201]["nox_gh"], 20.0 * (1 + (77.0 - 20.0) * 0.01) * k, places=9)
        self.assertAlmostEqual(r[200]["nox_gh"], 40.0 * k, places=9)

    def test_electric_truck_hotelling_energy_only(self):
        # An electric truck hotels on its battery or on shore power: energy only, no CO2, no fuel. MOVES divides by
        # an evefficiency row only where one exists (it has none for processes 90 and 91), unlike running exhaust.
        r = self.rates(cls=EV_TRUCK)
        for op, values in EV_HOTEL.items():
            self.assertEqual(r[op], dict({"energy_kJh": list(values.values())[0]},
                                         **dict.fromkeys(("co2_gh", "nox_gh", "co_gh", "thc_gh", "pm25_gh", "fuel_gh",
                                                          "fuel_mlh"), 0.0)), op)
        self.add("evefficiency", [9191, 62, 20, 607, 1950, 2060, 0.8, 0.5])
        self.assertAlmostEqual(self.rates(cls=EV_TRUCK)[203]["energy_kJh"], 7000.0 / 0.4, places=9)

    def test_hotelling_rows_in_emissionratebyage_are_refused(self):
        # The hotelling chain reads emissionrate only (the default databases have no process 90/91 rows by age). A
        # by-age row for the truck's extended-idle energy would be ignored without a word: refuse, naming class and
        # polProcess.
        from emissions.moves import hotelling
        energy_bin = hotelling._bins(running._data(self.db()), TRUCK)[9190]
        self.add("emissionratebyage", [energy_bin, 9190, 200, 3, 0.5, 0.5])
        with self.assertRaisesRegex(ValueError, r"62_20_2_1_2018.*emissionratebyage.*polProcess 9190"):
            self.rates()


class TestHotellingMix(HotellingCase):

    def test_mix_by_fuel_and_model_year_range(self):
        # The mix is MOVES's hotellingactivitydistribution row set for the class's fuel and model-year range, all four
        # opModes, 204 (engine off) included. MOVES takes the first zone that has rows at all: the county's zone
        # (countyID x 10), then its state's (stateID x 10000), then the national 990000; a fuel the chosen zone lacks
        # has no hotelling there.
        self.assertEqual(self.mix(), {200: 0.5, 201: 0.25, 203: 0.05, 204: 0.2})
        self.assertEqual(self.mix(ClassKey(62, 20, 2, 1, 2005)), {200: 0.7, 201: 0.1, 203: 0.0, 204: 0.2})
        self.assertEqual(self.mix(EV_TRUCK), {200: 0.0, 201: 0.0, 203: 0.75, 204: 0.25})
        self.add("hotellingactivitydistribution",
                 *hotelling_mix_rows(90000, 2, [(1950, 2060, {200: 0.4, 201: 0.4, 203: 0.0, 204: 0.2})]))
        self.assertEqual(self.mix(), {200: 0.4, 201: 0.4, 203: 0.0, 204: 0.2})   # state 9 beats the nation
        self.assertIsNone(self.mix(EV_TRUCK))   # the state zone has no electric rows: no hotelling, as in MOVES
        self.assertEqual(self.mix(county=10001), {200: 0.5, 201: 0.25, 203: 0.05, 204: 0.2})   # another state
        self.add("hotellingactivitydistribution",
                 *hotelling_mix_rows(90010, 2, [(1950, 2060, {200: 0.3, 201: 0.5, 203: 0.0, 204: 0.2})]))
        self.assertEqual(self.mix(), {200: 0.3, 201: 0.5, 203: 0.0, 204: 0.2})   # the county's own zone wins

    def test_gasoline_62_has_no_mix(self):
        # MOVES has hotelling mix rows for diesel, CNG and electric only: a gasoline long-haul truck does not hotel,
        # so its long stops stay engine-off. "No mix" (None) is what tells SUMO that, not an error.
        self.assertIsNone(self.mix(GAS_TRUCK))
        self.assertIsNone(self.mix(ClassKey(21, 20, 2, 1, 2018)))   # MOVES hotels source type 62 only

    def test_model_year_outside_every_range_names_the_class(self):
        # Fail loud: a fuel with hotelling rows but no range for the model year is a broken table, not "no hotelling".
        from emissions.moves import hotelling
        self.t["hotellingactivitydistribution"][1][:] = [r for r in self.t["hotellingactivitydistribution"][1]
                                                         if not (r[1] == 2 and r[2] == 1950)]
        with self.assertRaisesRegex(ValueError, "62_20_2_1_2005"):
            self.mix(ClassKey(62, 20, 2, 1, 2005))
        sc, cond = self.scenario()
        with self.assertRaisesRegex(ValueError, "62_20_2_1_2005"):
            hotelling.hotelling_mix(self.db(), ClassKey(62, 20, 2, 1, 2005), sc)

    def test_mix_over_one_refused(self):
        # The fractions of a hotelling hour are shares of one hour, and 204 (engine off) makes up what the others
        # leave. Over 1 the importer would book more than an hour of hotelling emissions for every hour parked, so
        # the class's mix is refused naming the class; a sum up to 1 (rounding aside) is fine.
        rows = self.t["hotellingactivitydistribution"][1]
        rows[:] = [r for r in rows if not (r[1] == 2 and r[2] == 2010)]
        self.add("hotellingactivitydistribution",
                 *hotelling_mix_rows(990000, 2, [(2010, 2060, {200: 0.8, 201: 0.3, 203: 0.0, 204: 0.0})]))
        with self.assertRaisesRegex(ValueError, "62_20_2_1_2018.*1.1"):
            self.mix()
        rows[:] = [r for r in rows if not (r[1] == 2 and r[2] == 2010)]
        self.add("hotellingactivitydistribution",
                 *hotelling_mix_rows(990000, 2, [(2010, 2060, {200: 0.8, 201: 0.2 + 1e-12, 203: 0.0, 204: 0.0})]))
        self.assertAlmostEqual(sum(self.mix().values()), 1.0, places=9)


class TestWarm(HotellingCase):

    def test_warm_reads_tables_once(self):
        # Each scan of emissionrate parses the whole dump table (seconds on the real database): after warm, no class
        # may rescan it or the mix table, the results must be those of a cold chain, and a class warm cannot place
        # (no model-year group for 2019) must not stop the others: hotelling_rates raises for it later, naming it.
        from emissions.moves import hotelling
        sc, cond = self.scenario()
        classes = (TRUCK, EV_TRUCK)
        cold = {c: (self.rates(cls=c), self.mix(cls=c)) for c in classes}
        db = self.db()
        orphan = ClassKey(62, 20, 2, 1, 2019)
        TABLES = ("emissionrate", "emissionratebyage", "hotellingactivitydistribution")
        scans = []
        rows = db.rows

        def counting(table):
            scans.append(table)
            return rows(table)
        with mock.patch.object(db, "rows", counting):
            hotelling.warm(db, sc, [orphan, TRUCK, EV_TRUCK, ClassKey(21, 20, 1, 1, 2018)])
            # emissionratebyage once for the by-age refusal (shared with running.warm's scan in an import)
            self.assertEqual(sorted(t for t in scans if t in TABLES),
                             ["emissionrate", "emissionratebyage", "hotellingactivitydistribution"])
            del scans[:]
            for c in classes:
                self.assertEqual((hotelling.hotelling_rates(db, sc, c, cond, hour=16),
                                  hotelling.hotelling_mix(db, c, sc)), cold[c], c.name())
            self.assertEqual([t for t in scans if t in TABLES], [])
        with self.assertRaisesRegex(KeyError, "2019"):
            hotelling.hotelling_rates(db, sc, orphan, cond, hour=16)

    def test_by_age_refusal_adds_no_scan_to_an_import(self):
        # emissionratebyage is the largest table (8 s per scan on the real database): the import's running.warm scans
        # it anyway, and that scan collects what the wear and hotelling refusals need, so it is read once in all
        from emissions.moves import hotelling, wear
        sc, cond = self.scenario()
        db = self.db()
        scans = []
        rows = db.rows

        def counting(table):
            scans.append(table)
            return rows(table)
        with mock.patch.object(db, "rows", counting):
            running.warm(db, [TRUCK])
            wear.warm(db, sc, [TRUCK])
            hotelling.warm(db, sc, [TRUCK])
            wear.wear_rates(db, sc, TRUCK, cond, hour=16)
            hotelling.hotelling_rates(db, sc, TRUCK, cond, hour=16)
        self.assertEqual(scans.count("emissionratebyage"), 1, scans)


class TestFuelUsageGroups(HotellingCase):

    def test_running_and_start_refuse_nonzero_fuel_usage_groups(self):
        # MOVES joins fuelusagefraction to each source bin by that bin's own model-year group; every chain here takes
        # one group per class (the energy polProcess's), which agrees with MOVES only while all rows are group 0. Phase
        # 3 made wear refuse anything else; running and start exhaust must not deviate silently either.
        from emissions.moves import hotelling, start
        for table in ("emissionrate", "emissionratebyage"):   # E85 burns like gasoline here
            clone(self.t, table, {"sourceBinID": running.source_bin_id(1, 1, 20, 38)},
                  {"sourceBinID": running.source_bin_id(5, 1, 20, 38)})
        flex = ClassKey(21, 20, 5, 1, 2018)
        self.add("fuelusagefraction", [9001, 2024, 0, 5, 1, 0.7], [9001, 2024, 0, 5, 5, 0.3])
        sc, cond = self.scenario()
        db = self.db()
        for chain in (running.running_rates, start.start_rates):   # group 0 only: accepted
            chain(db, sc, flex, cond, hour=16)
        self.add("fuelusagefraction", [9001, 2024, GROUP, 5, 1, 1.0])
        db = self.db()
        for chain in (running.running_rates, start.start_rates):
            with self.assertRaisesRegex(ValueError, "21_20_5_1_2018.*model-year group"):
                chain(db, sc, flex, cond, hour=16)
        self.add("fuelusagefraction", [9001, 2024, GROUP, 2, 2, 1.0])
        with self.assertRaisesRegex(ValueError, "62_20_2_1_2018.*model-year group"):
            hotelling.hotelling_rates(self.db(), sc, TRUCK, cond, hour=16)


if __name__ == "__main__":
    unittest.main()
