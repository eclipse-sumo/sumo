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

# @file    test_starts.py
# @author  Justin Stewart
# @date    2026-12-02

"""
MOVES start exhaust in bin/sumo (phase 2 spec 5.1-5.3 and 10): a vehicle marked moves.start books one start at its
departure, and every vehicle books one when it drives off after SUMO switched its engine off (EnergyParams::isOff,
a stop planned over shutOffStopDuration). The start's mass is spread over the steps of the first whole second at or
after the start, so those steps sum to exactly one start. The fictional data directory of synthetic.py makes a
start of opMode m in hour 0 CO2 m g (CO 2x, HC 3x, NOx 4x, PMx 5x; x10 in every other hour) and the expected mix
of a start without a soak time CO2 104.5 g. "Extra" is a run with the start minus the same run without it, so the
running emissions cancel. Skipped when the binaries are not built.
"""
import os
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import synthetic  # noqa: E402
from test_stateful import FLAT_NET, SUMO, TWO_NET, need_binaries, run_to_end  # noqa: E402

TS = 0.1
# emission-output attribute -> tripinfo / edge mean-data attribute
POLLUTANTS = {"CO2": "CO2_abs", "CO": "CO_abs", "HC": "HC_abs", "NOx": "NOx_abs", "PMx": "PMx_abs",
              "fuel": "fuel_abs", "electricity": "electricity_abs"}
# a start of opMode m in hour 0 (condition 0): mg per start of every pollutant per opMode id
PER_MODE_MG = {"CO2": 1000.0, "CO": 2000.0, "HC": 3000.0, "NOx": 4000.0, "PMx": 5000.0}
PIN = os.path.join(HERE, "data", "no_start.emission.xml")


def vtype(tid, cls, params=""):
    # a gentle deceleration (0.3) makes the vehicle stand in idle at its stops, not in braking
    return ('  <vType id="%s" emissionClass="MOVES/%s" maxSpeed="15" accel="3" decel="0.3" minGap="2" length="4">%s'
            '</vType>\n' % (tid, cls, params))


def params(**kv):
    return "".join('<param key="moves.%s" value="%s"/>' % (k, v) for k, v in kv.items())


class Run:
    """The outputs of one sumo run: tripinfo totals and emission-output rows per vehicle, edge mean-data totals."""

    def __init__(self, result, prefix):
        self.stdout = result.stdout
        self.returncode = result.returncode
        if result.returncode != 0:
            return
        self.trip = {}
        for ti in ET.parse(prefix + ".tripinfo.xml").getroot().iter("tripinfo"):
            em = ti.find("emissions")
            self.trip[ti.get("id")] = {p: float(em.get(a)) for p, a in POLLUTANTS.items()}
        self.rows = {}
        for ts in ET.parse(prefix + ".emission.xml").getroot().iter("timestep"):
            for v in ts.iter("vehicle"):
                self.rows.setdefault(v.get("id"), []).append(
                    (round(float(ts.get("time")), 1), {p: float(v.get(p)) for p in POLLUTANTS}))
        self.edges = {p: 0.0 for p in POLLUTANTS}
        for e in ET.parse(prefix + ".edgedata.xml").getroot().iter("edge"):
            for p, a in POLLUTANTS.items():
                self.edges[p] += float(e.get(a, 0.0))
        self.stops = {s.get("id"): (float(s.get("started")), float(s.get("ended")))
                      for s in ET.parse(prefix + ".stops.xml").getroot().iter("stopinfo")}


class TestStarts(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        need_binaries()
        cls.tmp = tempfile.mkdtemp(prefix="moves_starts_")
        cls.data = os.path.join(cls.tmp, "data")
        synthetic.write(cls.data)
        # the same directory with every start value 0: the control for starts that cannot be switched off (restarts)
        cls.data_zero = os.path.join(cls.tmp, "data_zero")
        synthetic.write(cls.data_zero, start_scale=0.0)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- helpers -------------------------------------------------------------------------------------------

    def routes(self, name, body):
        path = os.path.join(self.tmp, name + ".rou.xml")
        with open(path, "w") as f:
            f.write('<routes>\n%s</routes>\n' % body)
        return path

    def sumo(self, name, body, end, data=None, net=FLAT_NET, extra=(), check=True, consistent=True, step=TS):
        """Run bin/sumo to end (vehicles still driving are written as unfinished); with check the run must succeed and
        with consistent every consumer must agree: the tripinfo device totals, the emission-output rows (without the
        insertion row, which the device does not count) and the edge mean-data. An engine-off stop is not
        consistent: SUMO latches the stop at the end of a step, so the emission-output row of the step a stop is
        reached and of the step it is left disagree with the device (Task 2 report, the same for HBEFA4); the start
        itself is checked in every consumer by extra()."""
        prefix = os.path.join(self.tmp, name)
        add = prefix + ".add.xml"
        with open(add, "w") as f:
            f.write('<additional>\n  <edgeData id="ed" type="emissions" file="%s"/>\n</additional>\n'
                    % (prefix + ".edgedata.xml"))
        cmd = [SUMO, "-n", net, "-r", self.routes(name, body), "-a", add, "--moves-path", data or self.data,
               "--step-length", str(step), "--emission-output", prefix + ".emission.xml",
               "--emission-output.precision", "6", "--precision", "6", "--tripinfo-output", prefix + ".tripinfo.xml",
               "--tripinfo-output.write-unfinished", "--stop-output", prefix + ".stops.xml",
               "--device.emissions.probability", "1", "--no-step-log", "--seed", "1", "-e", str(end)] + list(extra)
        run = Run(run_to_end(cmd), prefix)
        run.step = step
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

    def extra(self, with_start, without, veh):
        """the tripinfo totals of veh with the start minus without; the emission-output rows of veh and the edge
        mean-data (all vehicles) must see the same difference, so no consumer misses or doubles the start"""
        out = {}
        a, b = dict(with_start.rows[veh]), dict(without.rows[veh])
        self.assertEqual(sorted(a), sorted(b), "both runs must have the same rows")
        first = min(a)   # the insertion row, which the device does not count
        for p in POLLUTANTS:
            out[p] = with_start.trip[veh][p] - without.trip[veh][p]
            tol = 1e-3 + 1e-9 * abs(out[p])
            rows = sum(a[t][p] - b[t][p] for t in a if t != first) * with_start.step
            self.assertAlmostEqual(rows, out[p], delta=tol, msg="%s: emission-output vs tripinfo" % p)
            trips = sum(with_start.trip[v][p] - without.trip[v][p] for v in with_start.trip)
            edges = with_start.edges[p] - without.edges[p]
            self.assertAlmostEqual(edges, trips, delta=tol, msg="%s: edge mean-data vs tripinfo" % p)
        return out

    def assert_start(self, extra, mode, scale=1.0, what=""):
        """the extra of one start of opMode mode (CO2 mode g, the others the synthetic multiples), times scale"""
        for p, mg in PER_MODE_MG.items():
            want = mg * mode * scale
            self.assertAlmostEqual(extra[p], want, delta=1e-9 * want, msg="%s %s" % (what, p))

    def diff_rows(self, with_start, without, veh):
        """{time: CO2 difference} of the rows where the two runs differ"""
        a, b = dict(with_start.rows[veh]), dict(without.rows[veh])
        return {t: a[t]["CO2"] - b[t]["CO2"] for t in a if abs(a[t]["CO2"] - b[t]["CO2"]) > 1e-6}

    def departure(self, name, vparams="", tparams="", depart="10.3", cls=synthetic.GASOLINE, end=40, extra=(),
                  check=True, step=TS):
        body = (vtype("t", cls, tparams) + '  <route id="r" edges="e"/>\n'
                '  <vehicle id="v" type="t" route="r" depart="%s" departSpeed="0">%s</vehicle>\n' % (depart, vparams))
        return self.sumo(name, body, end, extra=extra, check=check, step=step)

    def stop_body(self, stop, depart="0", leader=""):
        """'v' drives from 190 m to a stop at 200 m with the given stop attributes"""
        return (vtype("t", synthetic.GASOLINE) + '  <route id="r" edges="e"/>\n' + leader +
                '  <vehicle id="v" type="t" route="r" depart="%s" departSpeed="0" departPos="190">\n'
                '    <stop lane="e_0" endPos="200" %s/>\n  </vehicle>\n' % (depart, stop))

    def restart(self, name, stop, end, depart="0", extra=(), step=TS):
        """the stop run with the start tables and with the zero ones"""
        body = self.stop_body(stop, depart)
        return (self.sumo(name, body, end, extra=extra, consistent=False, step=step),
                self.sumo(name + "_zero", body, end, data=self.data_zero, extra=extra, consistent=False, step=step))

    def assert_booked_in_first_second_on(self, with_start, without, total_mg):
        """the extra is in exactly the steps of the first whole second at or after the step the engine is on again:
        SUMO holds the stop latch until the end of the departure step, so the first step that sees the engine on is
        the one after the stop's end"""
        started, ended = with_start.stops["v"]
        on = round(ended + TS, 1)
        k = float(int(on) if on == int(on) else int(on) + 1)
        diff = self.diff_rows(with_start, without, "v")
        self.assertEqual(sorted(diff), [round(k + TS * i, 1) for i in range(10)], "steps of the start")
        for t, d in diff.items():
            self.assertAlmostEqual(d, total_mg, delta=1e-6 * total_mg, msg="t=%g: the start's mass per second" % t)
        return started, ended

    # ---- departure -----------------------------------------------------------------------------------------

    def test_departure_start_with_soak_books_once(self):
        # 800 min is over 720: opMode 108, booked once (not every step, not every second)
        without = self.departure("dep0")
        with_start = self.departure("dep1", params(start="true", soak="800"))
        extra = self.extra(with_start, without, "v")
        self.assertAlmostEqual(extra["CO2"], 108000.0, delta=1e-9 * 108000.0)
        self.assertAlmostEqual(extra["CO"], 216000.0, delta=1e-9 * 216000.0)
        self.assertAlmostEqual(extra["HC"], 324000.0, delta=1e-9 * 324000.0)
        self.assertAlmostEqual(extra["NOx"], 432000.0, delta=1e-9 * 432000.0)
        self.assertAlmostEqual(extra["PMx"], 540000.0, delta=1e-9 * 540000.0)
        # fuel mass: 1080 kJ over 40 MJ/kg = 27 g; a gasoline class has no electricity
        self.assertAlmostEqual(extra["fuel"], 27000.0, delta=1e-9 * 27000.0)
        self.assertEqual(extra["electricity"], 0.0)

    def test_start_mass_lands_in_first_whole_second(self):
        # inserted at 10.3, the vehicle's first step with a state update begins at 10.4: the first whole second at
        # or after it is 11, so the start is in the rows of the steps 11.0 to 11.9 and nowhere else, 108 g / 1 s each
        without = self.departure("land0")
        with_start = self.departure("land1", params(start="true", soak="800"))
        diff = self.diff_rows(with_start, without, "v")
        self.assertEqual(sorted(diff), [round(11.0 + TS * i, 1) for i in range(10)])
        for t, d in diff.items():
            self.assertAlmostEqual(d, 108000.0, delta=1e-3, msg="t=%g" % t)

    def test_one_start_for_any_step_length(self):
        # spec 5.3: the steps of the start second sum to exactly one start. A step length that does not divide 1 s
        # (0.3: a step straddles the second's begin and end) or exceeds it (1.5, 2) gives each step the share it
        # overlaps; counting whole steps gave 0.9, 1.5, 2 or (1.5 s, departure at 9) 0 starts. The extra is checked in
        # tripinfo, emission-output and edge mean-data (extra()), and every run's consumers agree (sumo()).
        for step, depart in ((0.3, "10.2"), (1.5, "10.5"), (1.5, "9"), (2.0, "10")):
            what = "step %s, departure at %s" % (step, depart)
            without = self.departure("ts0_%s_%s" % (step, depart), depart=depart, step=step)
            with_start = self.departure("ts1_%s_%s" % (step, depart), params(start="true", soak="800"),
                                        depart=depart, step=step)
            self.assertEqual(with_start.rows["v"][0][0], float(depart), what + ": the insertion time")
            self.assert_start(self.extra(with_start, without, "v"), 108, what=what)
        # a restart shares the path: a 400 s stop (opMode 102) at step 0.3
        with_start, without = self.restart("ts_restart", 'duration="400"', 450, step=0.3)
        self.assert_start(self.extra(with_start, without, "v"), 102, what="restart at step 0.3")

    def test_expected_mix_without_soak(self):
        # no moves.soak: the expected mix of soak.csv, 0.5 * 101 + 0.5 * 108 = 104.5 g; in hour 1 (condition 1) x10,
        # the hour being the one of the departure
        without = self.departure("mix0")
        with_start = self.departure("mix1", params(start="true"))
        self.assert_start(self.extra(with_start, without, "v"), 104.5, what="hour 0")
        extra = ["-b", "3690"]
        without = self.departure("mix0h1", depart="3700.3", end=3730, extra=extra)
        with_start = self.departure("mix1h1", params(start="true"), depart="3700.3", end=3730, extra=extra)
        self.assert_start(self.extra(with_start, without, "v"), 104.5, scale=10.0, what="hour 1")

    def test_vtype_moves_start_applies_to_all_its_vehicles(self):
        # moves.start and moves.soak on the vType reach every vehicle of the type (EnergyParams::getVehicleParameter
        # falls back to the type's params): two vehicles, one 108 start each
        def body(tparams):
            return (vtype("t", synthetic.GASOLINE, tparams) + '  <route id="r" edges="e"/>\n'
                    '  <vehicle id="a" type="t" route="r" depart="1" departSpeed="0"/>\n'
                    '  <vehicle id="b" type="t" route="r" depart="5" departSpeed="0" departPos="100"/>\n')
        without = self.sumo("vt0", body(""), 40)
        with_start = self.sumo("vt1", body(params(start="true", soak="800")), 40)
        for veh in ("a", "b"):
            self.assert_start(self.extra(with_start, without, veh), 108, what=veh)

    def test_vehicle_param_overrides_vtype(self):
        # the vehicle's own params win over the type's: 'off' says moves.start=false under a type that marks every
        # departure, 'zero' keeps the type's start but replaces its 800 min soak with 0 (opMode 101)
        def body(tparams, off, zero):
            return (vtype("t", synthetic.GASOLINE, tparams) + '  <route id="r" edges="e"/>\n'
                    '  <vehicle id="off" type="t" route="r" depart="1" departSpeed="0">%s</vehicle>\n'
                    '  <vehicle id="zero" type="t" route="r" depart="5" departSpeed="0" departPos="100">%s'
                    '</vehicle>\n' % (off, zero))
        without = self.sumo("ov0", body("", "", ""), 40)
        with_start = self.sumo("ov1", body(params(start="true", soak="800"), params(start="false"), params(soak="0")),
                               40)
        self.assert_start(self.extra(with_start, without, "off"), 0, what="off")
        self.assert_start(self.extra(with_start, without, "zero"), 101, what="zero")

    def test_soak_zero_is_101(self):
        without = self.departure("s00")
        with_start = self.departure("s01", params(start="true", soak="0"))
        self.assert_start(self.extra(with_start, without, "v"), 101)

    def test_negative_soak_is_an_error(self):
        # a soak time that cannot be one must stop the run and say which vehicle has it, not book some start
        for value in ("-1", "abc"):
            run = self.departure("neg" + value, params(start="true", soak=value), check=False)
            self.assertNotEqual(run.returncode, 0, run.stdout)
            self.assertIn("'v'", run.stdout)
            self.assertIn("moves.soak", run.stdout)
            self.assertIn(value, run.stdout)

    def test_soak_without_start_warns_once_and_books_nothing(self):
        # moves.soak alone is not a start (moves.start defaults to false): nothing booked, one warning for the run
        def body(vparams):
            return (vtype("t", synthetic.GASOLINE) + '  <route id="r" edges="e"/>\n'
                    '  <vehicle id="a" type="t" route="r" depart="1" departSpeed="0">%s</vehicle>\n'
                    '  <vehicle id="b" type="t" route="r" depart="5" departSpeed="0" departPos="100">%s</vehicle>\n'
                    % (vparams, vparams))
        without = self.sumo("sw0", body(""), 40)
        with_soak = self.sumo("sw1", body(params(soak="800")), 40)
        for veh in ("a", "b"):
            self.assert_start(self.extra(with_soak, without, veh), 0, what=veh)
        self.assertEqual(with_soak.stdout.count("moves.soak"), 1, with_soak.stdout)
        self.assertNotIn("moves.soak", without.stdout)

    # ---- restart after engine-off --------------------------------------------------------------------------

    def test_restart_after_engine_off_uses_measured_soak(self):
        # a lane stop of 2000 s (33.3 min, opMode 103) is engine-off; the restart books one 103 start in the first
        # whole second at or after the engine is on again, and the engine-off rows stay 0
        with_start, without = self.restart("lane2000", 'duration="2000"', 2040)
        self.assert_start(self.extra(with_start, without, "v"), 103)
        started, ended = self.assert_booked_in_first_second_on(with_start, without, 103000.0)
        off = [e for t, e in with_start.rows["v"] if started + 1 <= t < ended - TS / 2]
        self.assertGreater(len(off), 19000)
        for e in off:
            self.assertEqual(list(e.values()), [0.0] * len(POLLUTANTS))

    def test_restart_after_parking_uses_measured_soak(self):
        # a parking of 4000 s (66.7 min, opMode 104): the vehicle leaves the road and gets no state update while
        # parked, the soak is still measured from the step it parked (Task 2's offSince) and booked once. The restart
        # at about 4008 s would be in hour 1 (condition 1, x10); the time offset of -3600 s makes it hour 0.
        with_start, without = self.restart("park4000", 'duration="4000" parking="true"', 4040,
                                           extra=["--moves-time-offset", "-3600"])
        self.assert_start(self.extra(with_start, without, "v"), 104)
        self.assert_booked_in_first_second_on(with_start, without, 104000.0)

    def test_auto_shutoff_restart_books_no_start(self):
        # shutOffAutoDuration switches the engine of a waiting vehicle off (isEngineOff) but that is not an engine-off
        # stop (isOff): the restart books nothing. 'v' waits 60 s behind 'l', which stands at a 60 s stop.
        tparams = '<param key="shutOffAutoDuration" value="10"/>'
        body = (vtype("t", synthetic.GASOLINE, tparams) + '  <route id="r" edges="e"/>\n'
                '  <vehicle id="l" type="t" route="r" depart="0" departSpeed="0" departPos="200">\n'
                '    <stop lane="e_0" endPos="210" duration="60"/>\n  </vehicle>\n'
                '  <vehicle id="v" type="t" route="r" depart="0" departSpeed="0" departPos="150"/>\n')
        with_start = self.sumo("auto", body, 100)
        without = self.sumo("auto_zero", body, 100, data=self.data_zero)
        # the engine was off: rows of 'v' that are 0 while it waits (after its first 10 s)
        self.assertGreater(sum(1 for t, e in with_start.rows["v"] if e["CO2"] == 0.0 and t > 20), 300,
                           "the auto shut-off never switched the engine off")
        for veh in ("l", "v"):
            self.assert_start(self.extra(with_start, without, veh), 0, what=veh)

    def test_restart_after_hour_boundary_uses_restart_condition(self):
        # Ruling R-P1: a 400 s stop (opMode 102) from about 3400 s, in hour 0 (condition 0), to about 3800 s, in hour
        # 1 (condition 1, x10): the start uses the condition of the restart hour, 1020 g
        with_start, without = self.restart("hour", 'duration="400"', 3840, depart="3395")
        started, ended = with_start.stops["v"]
        self.assertLess(started, 3600)
        self.assertGreater(ended, 3600)
        self.assert_start(self.extra(with_start, without, "v"), 102, scale=10.0)

    # ---- review focus --------------------------------------------------------------------------------------

    def test_teleport_does_not_rebook_start(self):
        # Review Focus 1: 'v' (moves.start, 800 min) is stuck behind 'b', which stands 1000 s on 'in', and teleports
        # after 10 s; re-entering the road after a teleport is not a departure: one start
        def body(vparams):
            return (vtype("t", synthetic.GASOLINE) + '  <route id="r" edges="in slow out"/>\n'
                    '  <vehicle id="b" type="t" route="r" depart="0" departSpeed="0" departPos="80">\n'
                    '    <stop lane="in_0" endPos="90" duration="1000"/>\n  </vehicle>\n'
                    '  <vehicle id="v" type="t" route="r" depart="0" departSpeed="0" departPos="20">%s</vehicle>\n'
                    % vparams)
        extra = ["--time-to-teleport", "10"]
        # 'b' stands at an engine-off stop (not consistent, see sumo()); the start of 'v' is checked by extra()
        without = self.sumo("tp0", body(""), 200, net=TWO_NET, extra=extra, consistent=False)
        with_start = self.sumo("tp1", body(params(start="true", soak="800")), 200, net=TWO_NET, extra=extra,
                               consistent=False)
        # the teleport re-enters 'v' on 'slow' through the insertion entry point (MSVehicle::enterLaneAtInsertion)
        self.assertIn("Teleporting vehicle 'v'", with_start.stdout)
        self.assertIn("Vehicle 'v' ends teleporting on edge 'slow'", with_start.stdout)
        self.assert_start(self.extra(with_start, without, "v"), 108)

    def test_old_datadir_without_start_tables(self):
        # Review Focus 2: a phase 1 data directory (no starts.csv, soak.csv) runs as before as long as no start is
        # booked; a booked start (a marked departure or a restart) stops the run naming the missing file and the
        # directory. Without soak.csv only the expected mix needs it.
        old = os.path.join(self.tmp, "data_old")
        synthetic.write(old, starts=False)

        def marked(**kv):
            # a short stop (no restart) and the departure marked with the given params
            return self.stop_body('duration="10"').replace('departPos="190">', 'departPos="190">' + params(**kv))

        body = self.stop_body('duration="100"')
        self.assertEqual(self.sumo("old_ok", body, 150, data=old).trip, self.sumo("new_ok", body, 150).trip)
        for name, body in (("old_dep", marked(start="true", soak="800")),
                           ("old_restart", self.stop_body('duration="400"'))):
            run = self.sumo(name, body, 450, data=old, check=False)
            self.assertNotEqual(run.returncode, 0, run.stdout)
            self.assertIn("starts.csv", run.stdout)
            self.assertIn(old, run.stdout)
        nosoak = os.path.join(self.tmp, "data_nosoak")
        synthetic.write(nosoak)
        os.remove(os.path.join(nosoak, "soak.csv"))
        self.sumo("nosoak_ok", marked(start="true", soak="800"), 40, data=nosoak)
        run = self.sumo("nosoak_mix", marked(start="true"), 40, data=nosoak, check=False)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("soak.csv", run.stdout)
        self.assertIn(nosoak, run.stdout)

    # ---- quantities ----------------------------------------------------------------------------------------

    def test_ev_start_reports_elec(self):
        # an electric class's start is energy: 1080 kJ / 3.6 = 300 Wh of electricity, and no CO2 (as running)
        without = self.departure("ev0", cls=synthetic.ELECTRIC)
        with_start = self.departure("ev1", params(start="true", soak="800"), cls=synthetic.ELECTRIC)
        extra = self.extra(with_start, without, "v")
        self.assertAlmostEqual(extra["electricity"], 300.0, delta=1e-9 * 300.0)
        self.assertEqual(extra["CO2"], 0.0)
        self.assertEqual(extra["fuel"], 0.0)

    def test_start_fuel_volume(self):
        # with volumetric fuel the start's fuel is its fuel_ml (gasoline 27 g / 700 g/l = 38.57 ml); CNG has no
        # density and reports 0 with the phase 1 warning, as its running fuel does
        vol = ["--emissions.volumetric-fuel"]
        without = self.departure("vol0", extra=vol)
        with_start = self.departure("vol1", params(start="true", soak="800"), extra=vol)
        want = 1080.0 / 40.0 / 700.0 * 1000.0
        # tripinfo writes 6 decimals
        self.assertAlmostEqual(self.extra(with_start, without, "v")["fuel"], want, delta=2e-6)
        cng = self.departure("cng", params(start="true", soak="800"), cls=synthetic.CNG, extra=vol)
        self.assertEqual(cng.trip["v"]["fuel"], 0.0)
        self.assertIn("has no fuel density", cng.stdout)

    def test_no_start_marked_is_byte_identical(self):
        # a run that marks no start and has no engine-off stop is the phase 1 run: its emission-output equals the
        # pin (data/no_start.emission.xml, from the root element on; the header holds the date and paths). The pin was
        # regenerated with the binary of 48ad43e78 (the sampling-instant fix) and checked against opmode.py for
        # vehicle g
        rou = self.routes("pin", pin_body())
        out = os.path.join(self.tmp, "pin.emission.xml")
        r = run_to_end(pin_cmd(rou, self.data, out))
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(out) as f:
            got = f.read()
        with open(PIN) as f:
            want = f.read()
        tag = "<emission-export"
        self.assertEqual(got[got.index(tag):], want[want.index(tag):])


def pin_body():
    """a gasoline vehicle with a 20 s stop (under shutOffStopDuration), an electric and a CNG one, departing at
    whole and mid-step times"""
    return (vtype("g", synthetic.GASOLINE) + vtype("e", synthetic.ELECTRIC) + vtype("c", synthetic.CNG) +
            '  <route id="r" edges="e"/>\n'
            '  <vehicle id="g" type="g" route="r" depart="0" departSpeed="0" departPos="10">\n'
            '    <stop lane="e_0" endPos="100" duration="20"/>\n  </vehicle>\n'
            '  <vehicle id="e" type="e" route="r" depart="2.5" departSpeed="0" departPos="400"/>\n'
            '  <vehicle id="c" type="c" route="r" depart="5.3" departSpeed="0" departPos="800"/>\n')


def pin_cmd(rou, data, out):
    """the run of the pinned emission-output: step 0.5, 40 s, the emission attributes only (a small fixture)"""
    return [SUMO, "-n", FLAT_NET, "-r", rou, "--moves-path", data, "--step-length", "0.5", "--emission-output", out,
            "--emission-output.precision", "6", "--emission-output.attributes", "CO2,CO,HC,NOx,PMx,fuel,electricity",
            "--no-step-log", "--seed", "1", "-e", "40"]


if __name__ == '__main__':
    unittest.main()
