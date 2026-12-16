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

# @file    test_helper_stateless.py
# @author  Justin Stewart
# @date    2026-11-20

"""
Drives the C++ MOVES emission helper through bin/emissionsMap and bin/emissionsDrivingCycle on the
fictional data directory of synthetic.py. Without per-vehicle state the helper uses the stateless mode
(no history, acceleration over one second, the condition of hour 0), so CO2 in mg/s reads back the operating
mode id. Skipped when the binaries are not built.
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = dict(os.environ, SUMO_HOME=os.path.abspath(os.path.join(HERE, '..', '..', '..', '..')))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', '..', 'tools'))
sys.path.insert(0, HERE)
from emissions.moves.opmode import Physics, assign_modes, running_mode  # noqa: E402
import synthetic  # noqa: E402
import sumolib  # noqa: E402

# the binaries of this tree unless <NAME>_BINARY says otherwise (checkBinary also adds .exe on Windows)
BIN = os.path.join(HERE, '..', '..', '..', '..', 'bin')
EMISSIONS_MAP = sumolib.checkBinary('emissionsMap', BIN)
DRIVING_CYCLE = sumolib.checkBinary('emissionsDrivingCycle', BIN)
MPH = 0.44704
PHYS = Physics(*synthetic.PHYSICS)
# Optional: a CSV with columns trace,second,speed_mph,grade_pct (e.g. MOVES drive schedules kept outside the repo).
TRACES_ENV = "MOVES_TRACES_CSV"


def need_binaries():
    for b in (EMISSIONS_MAP, DRIVING_CYCLE):
        if not os.path.exists(b):
            raise unittest.SkipTest("%s is not built (cmake --build ... --target emissionsMap emissionsDrivingCycle)"
                                    % b)


def synthetic_traces():
    """One fictional cycle with a stop, creep, hard and sustained mild braking, a climb and a descent."""
    speeds = [0, 0, 0.6, 3, 7, 12, 19, 26, 33, 40, 46, 51, 54, 54, 53, 51.8, 50.4, 48.9, 47.3, 45.6, 40, 33, 20, 10, 4,
              0.5, 0, 0, 8, 17, 28, 39, 45, 45, 45, 44, 43, 42, 41, 40, 39, 38]
    grades = [0] * 12 + [2.5] * 12 + [-3.0] * 18
    return {"synthetic": [(i + 1, s, g) for i, (s, g) in enumerate(zip(speeds, grades))]}


def load_traces():
    path = os.environ.get(TRACES_ENV)
    if not path:
        return synthetic_traces()
    traces = {}
    with open(path) as f:
        next(f)
        for line in f:
            name, sec, mph, grade = line.strip().split(",")
            traces.setdefault(name, []).append((int(sec), float(mph), float(grade)))
    return traces


class TestHelperStateless(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        need_binaries()
        cls.tmp = tempfile.mkdtemp(prefix="moves_helper_")
        cls.data = os.path.join(cls.tmp, "data")
        synthetic.write(cls.data)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def close(self, got, want, msg=None):
        # the tools print six significant digits
        self.assertAlmostEqual(got, want, delta=1e-5 * max(1.0, abs(want)), msg=msg)

    def run_tool(self, args):
        return subprocess.run(args, cwd=self.tmp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True, env=ENV)

    def point(self, cls, v, a, slope_deg, data=None, extra=()):
        """emissionsMap at the single point (v m/s, a m/s^2, slope deg); {pollutant: value}."""
        out = os.path.join(self.tmp, "map.csv")
        r = self.run_tool([EMISSIONS_MAP, "-e", "MOVES/" + cls, "--moves-path", data or self.data, "-o", out,
                           "--v-min", repr(v), "--v-max", repr(v), "--v-step", "1",
                           "--a-min", repr(a), "--a-max", repr(a), "--a-step", "1",
                           "--s-min", repr(slope_deg), "--s-max", repr(slope_deg), "--s-step", "1"] + list(extra))
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(out) as f:
            return {p: float(val) for _, _, _, p, val in (line.strip().split(";") for line in f)}

    def reference_mode(self, v, a, slope_deg):
        # the stateless rule is the reference rule on a two-second trace whose earlier second is v - a*1s
        v_mph, dv = v / MPH, a / MPH
        s = math.radians(slope_deg)
        return running_mode(assign_modes([v_mph - dv, v_mph], [s, s], PHYS)[1])

    def test_stateless_fallback_mode(self):
        # (v m/s, a m/s^2, slope deg, expected mode); the 15 m/s cruise is hand-computed: 33.6 mph, VSP 2.4 -> 22
        cases = [(0.0, 0.0, 0.0, 1),       # stopped: 501 has no exhaust row, so it counts as idle
                 (0.2, 0.0, 0.0, 1),       # below 1 mph
                 (10.0, -1.2, 0.0, 0),     # -2.7 mph/s: hard braking
                 (15.0, 0.0, 0.0, 22),
                 (3.0, 0.0, 0.0, 12),      # 6.7 mph: low speed class, VSP 0.22
                 (28.0, 0.5, 0.0, None),   # >= 50 mph, accelerating
                 (15.0, 0.3, 6.0, None),   # climbing
                 (15.0, 0.0, -6.0, None)]  # descending
        for v, a, s, mode in cases:
            expected = self.reference_mode(v, a, s)
            if mode is not None:
                self.assertEqual(expected, mode, "hand-computed mode disagrees with the reference port")
            got = self.point(synthetic.GASOLINE, v, a, s)
            # co2_gh = 3.6 * mode at hour 0's condition: 10x would mean another hour's condition was used
            self.close(got["CO2"], expected, (v, a, s))
            self.close(got["CO"], 2 * expected)
            self.close(got["HC"], 3 * expected)
            self.close(got["NOx"], 4 * expected)
            self.close(got["PMx"], 5 * expected)

    def test_ev_reports_elec_not_co2(self):
        got = self.point(synthetic.ELECTRIC, 15.0, 0.0, 0.0)   # mode 22
        self.assertEqual(got["CO2"], 0.0)
        self.assertEqual(got["fuel"], 0.0)
        # energy_kJh = 3600 * 22 -> 22 kJ/s -> /3.6 Wh/s
        self.close(got["electricity"], 22 / 3.6)
        self.close(got["NOx"], 4 * 22)
        # an ICE vehicle never reports electricity
        self.assertEqual(self.point(synthetic.GASOLINE, 15.0, 0.0, 0.0)["electricity"], 0.0)

    def test_fuel_is_the_data_dir_column(self):
        # mode 22 at 15 m/s: fuel_gh = 90 * 22 g/h is 550 mg/s; the volume column is ml/h, so /3600 gives ml/s
        got = self.point(synthetic.GASOLINE, 15.0, 0.0, 0.0)
        self.close(got["fuel"], 90.0 * 22 * 1000 / 3600)
        vol = self.point(synthetic.GASOLINE, 15.0, 0.0, 0.0, extra=["--emissions.volumetric-fuel"])
        self.close(vol["fuel"], 90.0 * 22 / synthetic.DENSITY * 1000 / 3600)

    def test_flex_fuel_mass_is_not_derived_from_the_energy(self):
        # a flex-fuel class burns two fuels; the importer writes the mass of the mix. Deriving it from the energy and
        # one energy content (the old way) would give 22 / 40 g/s here, 10 % off the column's 100 * 22 g/h
        got = self.point(synthetic.FLEX, 15.0, 0.0, 0.0)
        self.close(got["fuel"], synthetic.FLEX_GRAMS_PER_MODE * 22 * 1000 / 3600)
        self.assertGreater(abs(got["fuel"] - 22 / synthetic.ENERGY_CONTENT * 1000) / got["fuel"], 0.05)
        vol = self.point(synthetic.FLEX, 15.0, 0.0, 0.0, extra=["--emissions.volumetric-fuel"])
        self.close(vol["fuel"], synthetic.FLEX_ML_PER_MODE * 22 / 3600)
        self.close(got["CO2"], 22)   # the pollutants are unaffected

    def test_volumetric_fuel_without_density_is_zero_with_warning(self):
        # CNG has an energy content but no density: mass works, volume cannot be derived and must say so
        mass = self.point(synthetic.CNG, 15.0, 0.0, 0.0)
        self.close(mass["fuel"], 22 / 50.0 * 1000)
        out = os.path.join(self.tmp, "cng.csv")
        r = self.run_tool([EMISSIONS_MAP, "-e", "MOVES/" + synthetic.CNG, "--moves-path", self.data, "-o", out,
                           "--v-min", "15", "--v-max", "15", "--v-step", "1", "--a-min", "0", "--a-max", "0",
                           "--a-step", "1", "--s-min", "0", "--s-max", "0", "--s-step", "1",
                           "--emissions.volumetric-fuel"])
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(out) as f:
            fuel = [float(line.split(";")[4]) for line in f if line.split(";")[3] == "fuel"]
        self.assertEqual(fuel, [0.0])
        self.assertEqual(r.stdout.count("density"), 1, "one-time warning expected: " + r.stdout)

    def test_hour_zero_condition_in_stateless_use_is_reported_once(self):
        # emissionsMap, routing and meso have no per-vehicle state: they use the condition of hour 0, which is not the
        # condition of the other hours in this data directory
        r = self.run_tool([EMISSIONS_MAP, "-e", "MOVES/" + synthetic.GASOLINE, "--moves-path", self.data,
                           "-o", os.path.join(self.tmp, "w.csv"), "--v-min", "0", "--v-max", "20", "--v-step", "5"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(r.stdout.count("use the hour-0 condition"), 1, r.stdout)
        self.assertIn("routing, emissionsMap, mesoscopic", r.stdout)
        # nothing to report when every hour has the same condition
        flat = os.path.join(self.tmp, "uniform")
        synthetic.write(flat, uniform=True)
        r = self.run_tool([EMISSIONS_MAP, "-e", "MOVES/" + synthetic.GASOLINE, "--moves-path", flat,
                           "-o", os.path.join(self.tmp, "w2.csv"), "--v-min", "0", "--v-max", "20", "--v-step", "5"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("hour-0", r.stdout)

    def test_missing_row_of_a_later_condition_fails_at_load(self):
        # condition 1 serves hours 1-23: a gap there used to surface mid-run, hours after the start
        broken = os.path.join(self.tmp, "gap1")
        synthetic.write(broken)
        path = os.path.join(broken, "running.csv")
        with open(path) as f:
            lines = f.read().splitlines()
        with open(path, "w") as f:
            f.write("\n".join(line for line in lines if not line.startswith("%s,1,22," % synthetic.GASOLINE)) + "\n")
        r = self.run_tool([EMISSIONS_MAP, "-e", "MOVES/" + synthetic.GASOLINE, "--moves-path", broken,
                           "-o", os.path.join(self.tmp, "g.csv"), "--v-min", "0", "--v-max", "0", "--v-step", "1"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("opMode 22 (condition 1)", r.stdout)

    def test_old_data_dir_without_fuel_columns_is_refused(self):
        old = os.path.join(self.tmp, "old")
        synthetic.write(old)
        path = os.path.join(old, "running.csv")
        with open(path) as f:
            lines = f.read().splitlines()
        with open(path, "w") as f:
            f.write("\n".join(",".join(line.split(",")[:9]) for line in lines) + "\n")
        r = self.run_tool([EMISSIONS_MAP, "-e", "MOVES/" + synthetic.GASOLINE, "--moves-path", old,
                           "-o", os.path.join(self.tmp, "o.csv")])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("running.csv: expected the header", r.stdout)

    def test_unknown_class_errors(self):
        r = self.run_tool([EMISSIONS_MAP, "-e", "MOVES/21_20_1_1_1999", "--moves-path", self.data, "-o", "x.csv"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Unknown MOVES class '21_20_1_1_1999'", r.stdout)
        self.assertIn(self.data, r.stdout)

    def test_missing_moves_path_errors(self):
        # without SUMO_HOME: a SUMO_HOME with a shipped data set (this checkout's) would be loaded instead
        no_home = {k: v for k, v in os.environ.items() if k != "SUMO_HOME"}
        r = subprocess.run([EMISSIONS_MAP, "-e", "MOVES/" + synthetic.GASOLINE, "-o", "x.csv"], cwd=self.tmp,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, env=no_home)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(synthetic.GASOLINE, r.stdout)
        self.assertIn("--moves-path", r.stdout)
        self.assertIn("$SUMO_HOME/data/emissions/MOVES", r.stdout)
        # an empty SUMO_HOME is no SUMO_HOME: "" + "/data/emissions/MOVES" would be looked up at the root
        r = subprocess.run([EMISSIONS_MAP, "-e", "MOVES/" + synthetic.GASOLINE, "-o", "x.csv"], cwd=self.tmp,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True,
                           env=dict(no_home, SUMO_HOME=""))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("$SUMO_HOME/data/emissions/MOVES", r.stdout)

    def test_data_dir_load_is_logged_once(self):
        # the load is a message, which emissionsMap only prints with --verbose
        r = self.run_tool([EMISSIONS_MAP, "-v", "-e", "MOVES/" + synthetic.GASOLINE, "--moves-path", self.data,
                           "-o", os.path.join(self.tmp, "m.csv")])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(r.stdout.count("MOVES6.0.0"), 1, r.stdout)
        for needle in ("movesdb_synthetic", "99999", "2018"):
            self.assertIn(needle, r.stdout)

    def test_data_dir_without_exhaust_idle_row_errors_loudly(self):
        # mode 1 is what 501 falls back to; without it a lookup must raise, not return zeros
        broken = os.path.join(self.tmp, "no_idle")
        synthetic.write(broken, drop_modes=(1,))
        r = self.run_tool([EMISSIONS_MAP, "-e", "MOVES/" + synthetic.GASOLINE, "--moves-path", broken,
                           "-o", os.path.join(self.tmp, "m2.csv"), "--v-min", "0", "--v-max", "0", "--v-step", "1",
                           "--a-min", "0", "--a-max", "0", "--a-step", "1", "--s-min", "0", "--s-max", "0",
                           "--s-step", "1"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("opMode 1", r.stdout)

    def test_cycle_modes_match_reference(self):
        for name, rows in load_traces().items():
            cycle = os.path.join(self.tmp, name + ".csv")
            with open(cycle, "w") as f:
                for sec, mph, grade in rows:   # t;v;slope: with --compute-a the third column is the slope in degrees
                    f.write("%d;%r;%r\n" % (sec, mph * MPH, math.degrees(math.atan(grade / 100.0))))
            out = os.path.join(self.tmp, name + ".out")
            r = self.run_tool([DRIVING_CYCLE, "-e", "MOVES/" + synthetic.GASOLINE, "-t", cycle, "-o", out,
                               "--moves-path", self.data, "--compute-a", "--have-slope", "-q"])
            self.assertEqual(r.returncode, 0, r.stdout)
            expected = [running_mode(m) for m in assign_modes(
                [r_[1] for r_ in rows], [math.atan(r_[2] / 100.0) for r_ in rows], PHYS)]
            with open(out) as f:
                got = [float(line.split(";")[5]) for line in f]   # t;v;a;slope;CO;CO2;...
            self.assertEqual(len(got), len(rows) - 1)   # --compute-a consumes the first second
            for k, co2 in enumerate(got):
                self.close(co2, expected[k + 1], "%s second %d" % (name, rows[k + 1][0]))


class TestDataValidation(unittest.TestCase):
    """The loader refuses numbers that would flow into every emission of a class: nan, inf, and negative rates."""

    @classmethod
    def setUpClass(cls):
        need_binaries()
        cls.tmp = tempfile.mkdtemp(prefix="moves_validate_")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    COLUMNS = {"energy_kJh": 3, "co2_gh": 4, "nox_gh": 5, "co_gh": 6, "thc_gh": 7, "pm25_gh": 8, "fuel_gh": 9,
               "fuel_mlh": 10}

    def broken(self, name, table, cls, row_key, column, value):
        """A data directory in which one cell of the first row starting with row_key is replaced; its line number."""
        path = os.path.join(self.tmp, name)
        synthetic.write(path)
        f = os.path.join(path, table)
        with open(f) as fh:
            lines = fh.read().splitlines()
        i = next(k for k, line in enumerate(lines) if line.startswith(row_key))
        cells = lines[i].split(",")
        cells[column] = value
        lines[i] = ",".join(cells)
        with open(f, "w") as fh:
            fh.write("\n".join(lines) + "\n")
        return path, i + 1

    def lookup(self, data, cls=synthetic.GASOLINE):
        return subprocess.run([EMISSIONS_MAP, "-e", "MOVES/" + cls, "--moves-path", data, "-o",
                               os.path.join(self.tmp, "o.csv"), "--v-min", "15", "--v-max", "15", "--v-step", "1",
                               "--a-min", "0", "--a-max", "0", "--a-step", "1", "--s-min", "0", "--s-max", "0",
                               "--s-step", "1"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True, env=ENV)

    def test_nan_and_inf_in_any_rate_column_name_file_and_line(self):
        for column, index in self.COLUMNS.items():
            for bad in ("nan", "inf", "-inf"):
                data, line = self.broken("nonfinite", "running.csv", synthetic.GASOLINE,
                                         "%s,0,22," % synthetic.GASOLINE, index + 0, bad)
                r = self.lookup(data)
                self.assertNotEqual(r.returncode, 0, (column, bad))
                self.assertIn("running.csv:%d:" % line, r.stdout, (column, bad))
                self.assertIn("is not a finite number", r.stdout, (column, bad))

    def test_physics_must_be_finite_too(self):
        data, line = self.broken("physnan", "physics.csv", synthetic.GASOLINE, synthetic.GASOLINE + ",", 2, "nan")
        r = self.lookup(data)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("physics.csv:%d:" % line, r.stdout)
        self.assertIn("is not a finite number", r.stdout)

    def test_negative_rates_are_refused_naming_the_column(self):
        for column, index in self.COLUMNS.items():
            data, line = self.broken("negative", "running.csv", synthetic.GASOLINE,
                                     "%s,0,22," % synthetic.GASOLINE, index, "-0.5")
            r = self.lookup(data)
            self.assertNotEqual(r.returncode, 0, column)
            self.assertIn("running.csv:%d:" % line, r.stdout, column)
            self.assertIn("%s must not be negative" % column, r.stdout, column)

    def test_only_electric_classes_may_have_negative_energy(self):
        # regenerative braking: an EV's energy is negative, and that is reported as negative electricity
        data, _ = self.broken("regen", "running.csv", synthetic.ELECTRIC, "%s,0,22," % synthetic.ELECTRIC, 3,
                              "-7200.0")
        r = self.lookup(data, synthetic.ELECTRIC)
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(os.path.join(self.tmp, "o.csv")) as f:
            got = {p: float(v) for _, _, _, p, v in (line.strip().split(";") for line in f)}
        self.assertAlmostEqual(got["electricity"], -7200.0 / 3.6 / 3600.0, places=4)
        # an EV's other rates are still masses: not negative
        data, line = self.broken("regen2", "running.csv", synthetic.ELECTRIC, "%s,0,22," % synthetic.ELECTRIC, 5,
                                 "-1.0")
        r = self.lookup(data, synthetic.ELECTRIC)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("nox_gh must not be negative", r.stdout)

    def test_a_valid_directory_still_loads(self):
        data = os.path.join(self.tmp, "fine")
        synthetic.write(data)
        self.assertEqual(self.lookup(data).returncode, 0)


class TestOpModeCoverage(unittest.TestCase):
    """Every running operating mode and every bin edge of MOVESOpMode.cpp, through emissionsDrivingCycle.

    The road load is zero (A = B = C = 0, mass = fixedMassFactor = 1), so VSP = v * dv * MPH: a probe chooses the VSP
    by the speed change of its last second. CO2 in mg/s is the mode id. Expected modes come from opmode.py."""

    RUNNING = (0, 1, 11, 12, 13, 14, 15, 16, 21, 22, 23, 24, 25, 27, 28, 29, 30, 33, 35, 37, 38, 39, 40)
    # (speed class lower edge, [(VSP lower edge, mode)]) as MOVES defines them, written out again here
    CLASSES = ((1.0, [(None, 11), (0.0, 12), (3.0, 13), (6.0, 14), (9.0, 15), (12.0, 16)]),
               (25.0, [(None, 21), (0.0, 22), (3.0, 23), (6.0, 24), (9.0, 25), (12.0, 27), (18.0, 28), (24.0, 29),
                       (30.0, 30)]),
               (50.0, [(None, 33), (6.0, 35), (12.0, 37), (18.0, 38), (24.0, 39), (30.0, 40)]))
    CRUISE = (20.0, 40.0, 60.0)   # a speed inside each class, mph
    DELTA = 1e-6                  # how far from an edge the VSP of a probe is put

    @classmethod
    def setUpClass(cls):
        need_binaries()
        cls.tmp = tempfile.mkdtemp(prefix="moves_coverage_")
        cls.data = os.path.join(cls.tmp, "data")
        cls.phys = Physics(0.0, 0.0, 0.0, 1.0, 1.0)
        synthetic.write(cls.data, physics=(0.0, 0.0, 0.0, 1.0, 1.0))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @staticmethod
    def ms_for(mph):
        """A speed in m/s that the tool turns back into exactly mph: dividing by MPH does not always undo the
        multiplication, and a probe on a speed edge must not move by a rounding error."""
        x = mph * MPH
        for k in range(-16, 17):
            c = x
            for _ in range(abs(k)):
                c = math.nextafter(c, math.inf if k > 0 else -math.inf)
            if c / MPH == mph:
                return c
        raise AssertionError("no speed in m/s maps back to %r mph" % mph)

    def bin_mode(self, speed_class, vsp):
        mode = None
        for lower, m in self.CLASSES[speed_class][1]:
            if lower is None or vsp >= lower:
                mode = m
        return mode

    def probes(self):
        """[(label, speeds in m/s of the probe's seconds, intended mode of the last one)]"""
        out = []

        def steady(label, mph, mode):   # three seconds at one speed: the last has no speed change, VSP exactly 0
            ms = self.ms_for(mph) if isinstance(mph, float) else mph
            out.append((label, [ms] * 4, mode))

        def ramp(label, cur_mph, vsp, mode):   # the last second changes speed so that VSP is vsp
            dv = vsp / (cur_mph * MPH * MPH)
            speeds = [(cur_mph - dv) * MPH] * 3 + [cur_mph * MPH]
            out.append((label, speeds, mode))

        for k, (lower, bins) in enumerate(self.CLASSES):
            cruise = self.CRUISE[k]
            for edge, mode in bins:
                if edge is None:
                    continue
                below = self.bin_mode(k, edge - 2 * self.DELTA)
                ramp("class %d vsp %g-" % (k, edge), cruise, edge - self.DELTA, below)
                ramp("class %d vsp %g+" % (k, edge), cruise, edge + self.DELTA, mode)
            ramp("class %d deep negative" % k, cruise, -1.0, bins[0][1])
            steady("class %d vsp exactly 0" % k, cruise, self.bin_mode(k, 0.0))
        # exact speed edges: the speed class starts at the edge, so a speed one ulp below belongs to the one before
        steady("1 mph", 1.0, 12)
        steady("just below 1 mph", math.nextafter(1.0, 0.0), 1)
        steady("25 mph", 25.0, 22)
        steady("just below 25 mph", math.nextafter(25.0, 0.0), 12)
        steady("50 mph", 50.0, 33)
        steady("just below 50 mph", math.nextafter(50.0, 0.0), 22)
        steady("stopped", 0.0, 1)
        steady("creep", 0.6 * MPH, 1)
        # braking: -2 mph/s in one second at once, or more than -1 mph/s in three seconds in a row
        out.append(("one hard second", [30 * MPH] * 3 + [32.001 * MPH, 30 * MPH], 0))
        out.append(("just not hard", [30 * MPH] * 3 + [31.99 * MPH, 30 * MPH], 21))
        out.append(("three slow seconds", [30 * MPH] * 3 + [33.03 * MPH, 32.02 * MPH, 31.01 * MPH, 30 * MPH], 0))
        out.append(("two slow seconds", [30 * MPH] * 3 + [32.02 * MPH, 31.01 * MPH, 30 * MPH], 21))
        out.append(("three just not slow", [30 * MPH] * 3 + [32.97 * MPH, 31.98 * MPH, 30.99 * MPH, 30 * MPH], 21))
        return out

    def test_every_running_mode_and_edge_is_classified_as_the_reference_does(self):
        rows, probe_rows = [], []   # speeds in m/s, and (label, row index, intended mode)
        for label, speeds, mode in self.probes():
            rows.extend(speeds)
            probe_rows.append((label, len(rows) - 1, mode))
        mph = [v / MPH for v in rows]
        oracle = [running_mode(m) for m in assign_modes(mph, [0.0] * len(rows), self.phys)]
        # the construction really hits each intended bin (a probe that missed its bin would test nothing)
        for label, i, mode in probe_rows:
            self.assertEqual(oracle[i], mode, "%s: the reference puts it in mode %d, not the intended %d"
                             % (label, oracle[i], mode))
        self.assertEqual(sorted(set(oracle)), sorted(self.RUNNING), "the cycle must visit all 23 running modes")
        cycle = os.path.join(self.tmp, "all.csv")
        with open(cycle, "w") as f:
            for t, v in enumerate(rows):
                f.write("%d;%r\n" % (t + 1, v))
        out = os.path.join(self.tmp, "all.out")
        r = subprocess.run([DRIVING_CYCLE, "-e", "MOVES/" + synthetic.GASOLINE, "-t", cycle, "-o", out,
                            "--moves-path", self.data, "--compute-a", "-q"], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True, env=ENV)
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(out) as f:
            got = [float(line.split(";")[5]) for line in f]   # t;v;a;slope;CO;CO2
        self.assertEqual(len(got), len(rows) - 1)             # --compute-a consumes the first row
        for i, co2 in enumerate(got):
            self.assertAlmostEqual(co2, oracle[i + 1], delta=1e-5 * max(1.0, oracle[i + 1]),
                                   msg="row %d (%s)" % (i + 1, [p[0] for p in probe_rows if p[1] == i + 1]))
        self.assertEqual(sorted(set(round(c) for c in got)), sorted(self.RUNNING))


if __name__ == '__main__':
    unittest.main()
