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

# @file    test_wear_sim.py
# @author  Justin Stewart
# @date    2026-12-04

"""
MOVES brake and tire wear in bin/sumo (phase 3 spec 4.1 and 9): --moves-pm chooses what PMx is (exhaust, the
default; brake; tire; total = exhaust + brake + tire) and --moves-pm-size its size (2.5, the default, or 10 through
the pm10.csv ratios). Brake wear follows the running opMode of the second, with 501 (standing still) kept apart from
idle; tire wear the speed band of the second (400 standing still). Wear follows the vehicle's motion, not its engine:
an engine-off stop on the lane still has the standing rates, a vehicle parked off the lane has none.
The fictional data directory of synthetic.py makes brake PM 1000 + mode mg/s, tire PM 2000 + mode mg/s and exhaust PMx
5 x mode mg/s (all x10 in every hour but hour 0); the PM10 ratios are exhaust running 1.5, exhaust start 1.25, brake
2, tire 4. Skipped when the binaries are not built.
"""
import os
import re
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import synthetic  # noqa: E402
from test_stateful import FLAT_NET, SUMO, TWO_NET, need_binaries, run_to_end  # noqa: E402
from test_starts import PIN, POLLUTANTS, Run, params, pin_body, pin_cmd  # noqa: E402

TS = 0.1
BRAKE = synthetic.BRAKE_BASE
TIRE = synthetic.TIRE_BASE


def vtype(tid="t", cls=synthetic.GASOLINE, max_speed=15, decel=3, extra=""):
    # sigma 0: no dawdling, so a vehicle at its maximum speed keeps it exactly
    return ('  <vType id="%s" emissionClass="MOVES/%s" maxSpeed="%s" accel="3" decel="%s" sigma="0" minGap="2" '
            'length="4"%s/>\n' % (tid, cls, max_speed, decel, extra))


def close(a, b, rel=1e-9):
    """equal up to the output's 6 decimals and a relative 1e-9"""
    return abs(a - b) <= 2e-6 + rel * abs(b)


class TestWearSim(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        need_binaries()
        cls.tmp = tempfile.mkdtemp(prefix="moves_wear_")
        cls.data = os.path.join(cls.tmp, "data")
        synthetic.write(cls.data)
        # a phase 2 directory: start tables, no wear tables
        cls.old = os.path.join(cls.tmp, "old")
        synthetic.write(cls.old, wear=False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- helpers -------------------------------------------------------------------------------------------

    def sumo(self, name, body, end, pm=None, size=None, data=None, net=FLAT_NET, extra=(), check=True,
             consistent=True, step=TS):
        """Run bin/sumo with --moves-pm pm and --moves-pm-size size (not given when None); with check the run must
        succeed and with consistent the tripinfo device, the emission-output rows (without the insertion row, which
        the device does not count) and the edge mean-data must agree on every pollutant, PMx included"""
        prefix = os.path.join(self.tmp, name)
        with open(prefix + ".rou.xml", "w") as f:
            f.write('<routes>\n%s</routes>\n' % body)
        with open(prefix + ".add.xml", "w") as f:
            f.write('<additional>\n  <edgeData id="ed" type="emissions" file="%s"/>\n</additional>\n'
                    % (prefix + ".edgedata.xml"))
        options = (["--moves-pm", pm] if pm else []) + (["--moves-pm-size", size] if size else [])
        cmd = [SUMO, "-n", net, "-r", prefix + ".rou.xml", "-a", prefix + ".add.xml", "--moves-path",
               data or self.data, "--step-length", str(step), "--emission-output", prefix + ".emission.xml",
               "--emission-output.precision", "6", "--precision", "6", "--tripinfo-output", prefix + ".tripinfo.xml",
               "--tripinfo-output.write-unfinished", "--stop-output", prefix + ".stops.xml",
               "--device.emissions.probability", "1", "--no-step-log", "--seed", "1", "-e", str(end)]
        run = Run(run_to_end(cmd + options + list(extra)), prefix)
        run.prefix = prefix
        if check:
            self.assertEqual(run.returncode, 0, run.stdout)
        if check and consistent:
            for p in POLLUTANTS:
                trip = sum(t[p] for t in run.trip.values())
                rows = sum(sum(e[p] for t, e in r[1:]) for r in run.rows.values()) * step
                tol = 1e-3 + 1e-9 * abs(trip)
                self.assertAlmostEqual(rows, trip, delta=tol, msg="%s: emission-output vs tripinfo" % p)
                self.assertAlmostEqual(run.edges[p], trip, delta=tol, msg="%s: edge mean-data vs tripinfo" % p)
        return run

    def pm_rows(self, run, veh):
        """{time: PMx} of the emission-output rows of veh"""
        return {t: e["PMx"] for t, e in run.rows[veh]}

    def edge_pm(self, run, edge):
        """PMx_abs of one edge in the edge mean-data"""
        for e in ET.parse(run.prefix + ".edgedata.xml").getroot().iter("edge"):
            if e.get("id") == edge:
                return float(e.get("PMx_abs"))
        self.fail("no edge data for %s" % edge)

    def drive_body(self, vparams=""):
        """'v' departs standing, accelerates to 15 m/s, brakes hard into a 20 s lane stop (engine on) and drives off
        again: idle, standing, braking, cruising and accelerating seconds"""
        return (vtype(decel=6) + '  <route id="r" edges="e"/>\n'
                '  <vehicle id="v" type="t" route="r" depart="0.3" departSpeed="0" departPos="10">%s\n'
                '    <stop lane="e_0" endPos="400" duration="20"/>\n  </vehicle>\n' % vparams)

    # ---- modes ---------------------------------------------------------------------------------------------

    def test_stopped_vs_creeping_brake_and_tire_modes(self):
        # Review Focus 1: standing still is brake 501 and tire 400, not idle (brake 1) or the lowest speed band
        # (tire 401). 'v' stands 10 s at a lane stop (engine on) and then creeps at 0.4 m/s (0.89 mph: running
        # opMode 1, tire band 401 under 2.5 mph).
        body = (vtype(max_speed=0.4) + '  <route id="r" edges="e"/>\n'
                '  <vehicle id="v" type="t" route="r" depart="0" departSpeed="0" departPos="10">\n'
                '    <stop lane="e_0" endPos="10" duration="10"/>\n  </vehicle>\n')
        for pm, standing, creeping in (("brake", BRAKE + 501, BRAKE + 1), ("tire", TIRE + 400, TIRE + 401)):
            run = self.sumo("creep_" + pm, body, 40, pm=pm)
            started, ended = run.stops["v"]
            rows = self.pm_rows(run, "v")
            stood = [pmx for t, pmx in rows.items() if started + 1 <= t <= ended - 1]
            crept = [pmx for t, pmx in rows.items() if t >= ended + 3]
            self.assertGreater(len(stood), 50, pm)
            self.assertGreater(len(crept), 50, pm)
            self.assertEqual(set(stood), {standing}, pm + " standing")
            self.assertEqual(set(crept), {creeping}, pm + " creeping")

    def test_brake_uses_braking_mode_0(self):
        # a hard deceleration (6 m/s2, 13 mph/s) is running opMode 0, brake 1000 mg/s; cruising at 15 m/s
        # (33.6 mph) is a VSP bin of the 25-50 mph class, never 0
        run = self.sumo("braking", self.drive_body(), 60, pm="brake")
        started = run.stops["v"][0]
        rows = self.pm_rows(run, "v")
        braking = [pmx for t, pmx in rows.items() if started - 3 <= t < started]
        self.assertIn(BRAKE + 0, braking)
        self.assertNotIn(BRAKE + 0, [pmx for t, pmx in rows.items() if t < started - 5])

    # ---- composition ---------------------------------------------------------------------------------------

    def test_pm_total_is_exhaust_plus_brake_plus_tire(self):
        # --moves-pm total is the sum of the three components in every consumer, and each component run reports
        # only its own: brake and tire are not exhaust (the departure books a start, part of exhaust)
        body = self.drive_body(params(start="true", soak="800"))
        runs = {pm: self.sumo("total_" + pm, body, 60, pm=pm) for pm in ("exhaust", "brake", "tire", "total")}
        default = self.sumo("total_default", body, 60)
        self.assertEqual(default.trip, runs["exhaust"].trip, "exhaust is the default")
        parts = ("exhaust", "brake", "tire")
        for t, pmx in self.pm_rows(runs["total"], "v").items():
            want = sum(self.pm_rows(runs[p], "v")[t] for p in parts)
            self.assertTrue(close(pmx, want), "t=%g: total %r, components %r" % (t, pmx, want))
        trip = sum(runs[p].trip["v"]["PMx"] for p in parts)
        self.assertTrue(close(runs["total"].trip["v"]["PMx"], trip, 1e-12))
        edges = sum(runs[p].edges["PMx"] for p in parts)
        self.assertTrue(close(runs["total"].edges["PMx"], edges, 1e-12))
        for p in parts:
            self.assertGreater(runs[p].trip["v"]["PMx"], 1000.0, p)
        # the other pollutants do not depend on the PM option
        for p in ("brake", "tire", "total"):
            self.assertEqual(runs[p].trip["v"]["CO2"], runs["exhaust"].trip["v"]["CO2"])

    def test_pm_size_10_uses_the_ratios(self):
        # Ruling R2: PM10 is PM2.5 times the pm10.csv ratio of its process: running exhaust 1.5, start exhaust 1.25,
        # brake 2, tire 4. The start is a run with moves.start minus one without (5 x 108 g of PM2.5 per start).
        def run(name, pm, size, vparams=""):
            return self.sumo("size_%s_%s_%s" % (name, pm, size), self.drive_body(vparams), 60, pm=pm,
                             size=size).trip["v"]
        start = params(start="true", soak="800")
        ex25, ex10 = run("plain", "exhaust", "2.5"), run("plain", "exhaust", "10")
        st25, st10 = run("start", "exhaust", "2.5", start), run("start", "exhaust", "10", start)
        self.assertTrue(close(ex10["PMx"], 1.5 * ex25["PMx"]), "running exhaust")
        self.assertTrue(close(st25["PMx"] - ex25["PMx"], 5 * 108000.0, 1e-6), "start PM2.5")
        self.assertTrue(close(st10["PMx"] - ex10["PMx"], 1.25 * 5 * 108000.0, 1e-6), "start PM10")
        for pm, ratio in (("brake", 2.0), ("tire", 4.0)):
            self.assertTrue(close(run("plain", pm, "10")["PMx"], ratio * run("plain", pm, "2.5")["PMx"]), pm)
        # PM10 of total is the PM10 of the components
        total = run("start", "total", "10", start)["PMx"]
        parts = st10["PMx"] + 2.0 * run("plain", "brake", "2.5")["PMx"] + 4.0 * run("plain", "tire", "2.5")["PMx"]
        self.assertTrue(close(total, parts, 1e-12), "total PM10")
        self.assertEqual(ex10["CO2"], ex25["CO2"], "the size is about PM only")

    # ---- data directories and options ----------------------------------------------------------------------

    def test_old_datadir_default_unchanged_and_wear_options_error(self):
        # Review Focus 2: a phase 2 data directory (no wear.csv, pm10.csv) runs as before with the default options;
        # an option that needs the wear tables stops the run at load naming the missing file, the directory and the
        # importer; a value that is not one of the option's stops it naming the option
        body = self.drive_body()
        new = self.sumo("old_new", body, 60)
        old = self.sumo("old_old", body, 60, data=self.old)
        self.assertEqual(old.trip, new.trip)
        self.assertEqual(old.rows, new.rows)
        late = body.replace('depart="0.3"', 'depart="30"')
        for name, pm, size, missing in (("brake", "brake", None, "wear.csv"), ("tire", "tire", None, "wear.csv"),
                                        ("total", "total", None, "wear.csv"), ("size", None, "10", "pm10.csv")):
            run = self.sumo("old_" + name, late, 60, pm=pm, size=size, data=self.old, check=False)
            self.assertNotEqual(run.returncode, 0, run.stdout)
            for text in (missing, self.old, "importer.py"):
                self.assertIn(text, run.stdout, name)
            # at load: the simulation never ran a step with the vehicle (it departs at 30 s)
            with open(run.prefix + ".emission.xml") as f:
                self.assertNotIn('<vehicle id="v"', f.read(), name)
        nopm10 = os.path.join(self.tmp, "nopm10")
        synthetic.write(nopm10)
        os.remove(os.path.join(nopm10, "pm10.csv"))
        self.sumo("nopm10_ok", body, 60, pm="total", data=nopm10)
        run = self.sumo("nopm10_10", body, 60, size="10", data=nopm10, check=False)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("pm10.csv", run.stdout)
        for option, value in (("--moves-pm", "brakes"), ("--moves-pm-size", "5")):
            run = self.sumo("bad" + option, body, 60, extra=[option, value], check=False)
            self.assertNotEqual(run.returncode, 0, run.stdout)
            self.assertIn(option[2:], run.stdout)
            self.assertIn(value, run.stdout)

    def test_default_option_byte_identical_with_wear_tables(self):
        # with the wear tables present and --moves-pm exhaust, the emission-output is the phase 2 pin
        # (data/no_start.emission.xml, from the root element on; regenerated with the binary of 48ad43e78, the
        # sampling-instant fix), and the edge mean-data and tripinfo of a run equal
        # those of a phase 2 directory byte for byte, except for the PM component fields that the tripinfo has with
        # the wear tables (spec 9, test_wear_fields.py)
        rou = os.path.join(self.tmp, "pin.rou.xml")
        with open(rou, "w") as f:
            f.write('<routes>\n%s</routes>\n' % pin_body())
        out = os.path.join(self.tmp, "pin.emission.xml")
        r = run_to_end(pin_cmd(rou, self.data, out) + ["--moves-pm", "exhaust"])
        self.assertEqual(r.returncode, 0, r.stdout)
        tag = "<emission-export"
        with open(out) as f:
            got = f.read()
        with open(PIN) as f:
            want = f.read()
        self.assertEqual(got[got.index(tag):], want[want.index(tag):])
        body = self.drive_body(params(start="true", soak="800"))
        new = self.sumo("pin_new", body, 60, pm="exhaust")
        old = self.sumo("pin_old", body, 60, data=self.old)
        for suffix, tag in ((".edgedata.xml", "<meandata"), (".tripinfo.xml", "<tripinfos"),
                            (".emission.xml", "<emission-export")):
            with open(new.prefix + suffix) as f:
                got = f.read()
            with open(old.prefix + suffix) as f:
                want = f.read()
            if suffix == ".tripinfo.xml":
                self.assertIn("PMx_brake_abs=", got)
                got = re.sub(r' PMx_(exhaust|brake|tire)_abs="[^"]*"', "", got)
            self.assertEqual(got[got.index(tag):], want[want.index(tag):], suffix)

    # ---- motion, not engine --------------------------------------------------------------------------------

    def test_parked_has_no_wear_engine_off_lane_stop_has_stopped_wear(self):
        # Review Focus 4: brake and tire follow the vehicle's motion. Standing on the lane is brake 501 + tire 400
        # (1501 + 2400 mg/s) whether the engine runs (20 s stop: plus idle exhaust 5 mg/s) or not (400 s stop, over
        # shutOffStopDuration: exhaust 0). A vehicle parked off the lane has no wear: blocked from leaving its
        # parking it idles (exhaust 5 mg/s), with no brake or tire wear.
        standing = BRAKE + 501 + TIRE + 400
        for duration, exhaust in ((20, 5.0), (400, 0.0)):
            body = (vtype() + '  <route id="r" edges="e"/>\n'
                    '  <vehicle id="v" type="t" route="r" depart="0" departSpeed="0" departPos="190">\n'
                    '    <stop lane="e_0" endPos="200" duration="%d"/>\n  </vehicle>\n' % duration)
            run = self.sumo("lane%d" % duration, body, duration + 40, pm="total", consistent=False)
            started, ended = run.stops["v"]
            stood = [(e["PMx"], e["CO2"]) for t, e in run.rows["v"] if started + 1 <= t <= ended - 1]
            self.assertGreater(len(stood), 10 * duration - 30)
            self.assertEqual({pmx for pmx, co2 in stood}, {standing + exhaust}, "stop of %d s" % duration)
            if exhaust == 0.0:
                self.assertEqual({co2 for pmx, co2 in stood}, {0.0}, "the engine is off")
        # 'p' parks 5 s; 'b' stands at a stop in front of the parking's exit from about 15 s to 115 s
        body = (vtype() + '  <route id="r" edges="e"/>\n'
                '  <vehicle id="p" type="t" route="r" depart="0" departSpeed="15" departPos="400">\n'
                '    <stop lane="e_0" endPos="600" duration="5" parking="true"/>\n  </vehicle>\n'
                '  <vehicle id="b" type="t" route="r" depart="15" departSpeed="0" departPos="597">\n'
                '    <stop lane="e_0" endPos="600" duration="100"/>\n  </vehicle>\n')
        for pm, want in (("total", 5.0), ("brake", 0.0), ("tire", 0.0)):
            run = self.sumo("parked_" + pm, body, 140, pm=pm, consistent=False)
            blocked = [pmx for t, pmx in self.pm_rows(run, "p").items() if 25 <= t <= 105]
            self.assertGreater(len(blocked), 700, "%s: 'p' never waited to leave its parking" % pm)
            self.assertEqual(set(blocked), {want}, pm)
            # back on the road it wears again
            self.assertGreater(max(pmx for t, pmx in self.pm_rows(run, "p").items() if t > 125), 1000.0, pm)

    # ---- step lengths --------------------------------------------------------------------------------------

    def test_wear_at_step_0_3_and_2_s(self):
        # wear is booked per step from the mode of the second, so a step that does not divide 1 s (0.3) and one
        # above it (2) give the totals of 1 s steps on a constant-speed segment: 'v' crosses 'slow' (943.28 m) at
        # 10 m/s (22.4 mph: brake mode 12 of the 1-25 mph class, VSP 1.13; tire band 405) in 94.328 s and arrives
        # at its end at that speed (before the junction at the end of 'slow', where it would slow down). The edge
        # mean-data has no junction (internal) lanes, so only 'slow' is compared.
        body = (vtype(max_speed=10) + '  <route id="r" edges="in slow"/>\n'
                '  <vehicle id="v" type="t" route="r" depart="0" departSpeed="10"/>\n')
        for pm, rate in (("brake", BRAKE + 12), ("tire", TIRE + 405)):
            run = self.sumo("step1_" + pm, body, 200, pm=pm, net=TWO_NET, step=1.0, consistent=False)
            self.assertEqual(set(self.pm_rows(run, "v").values()), {rate}, pm + ": the speed was not constant")
            ref = self.edge_pm(run, "slow")
            self.assertTrue(close(ref, rate * 94.328), "%s: %r vs %r" % (pm, ref, rate * 94.328))
            for step in (0.3, 2.0):
                got = self.edge_pm(self.sumo("step%s_%s" % (step, pm), body, 200, pm=pm, net=TWO_NET, step=step,
                                             consistent=False),
                                   "slow")
                self.assertTrue(close(got, ref), "%s at step %s: %r vs %r" % (pm, step, got, ref))


if __name__ == '__main__':
    unittest.main()
