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

# @file    test_hotelling_sim.py
# @author  Justin Stewart
# @date    2026-12-05

"""
MOVES extended idle and hotelling in bin/sumo: a long-haul combination truck (source type 62)
whose fuel has a hotelling mix does not switch everything off at a stop planned for at least
--moves-hotelling-threshold seconds (default 3600; the planned duration SUMO latches at the stop's begin, as
EnergyParams::isOff uses): every exhaust quantity is the mix of the hotelling opModes 200 (extended idle), 201 (APU)
and 203 (shore power) of the hour's condition, shore-power energy goes to electricity, and brake and tire wear stay
those of a standing vehicle. Without this a parked truck emits nothing all night, which is the largest exhaust source
MOVES has for these trucks after driving. Every other vehicle and every shorter stop keeps the engine-off zero, and
the output of a run without such a stop is byte for byte that of a data directory without hotelling tables.
The fictional data directory of synthetic.py makes the diesel truck's hotelling CO2 3201 mg/s (CO 2x, HC 3x, NOx 4x,
PMx 5x; x10 in every hour but hour 0), its shore-power electricity 0.25 * 36000 kJ/h = 0.694 Wh/s and the electric
truck's 0.8 * 36000 kJ/h = 2.222 Wh/s. Skipped when the binaries are not built.
"""
import contextlib
import os
import re
import shutil
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import synthetic  # noqa: E402
from test_stateful import FLAT_NET, SUMO, need_binaries, run_to_end, start_traci  # noqa: E402
from test_starts import PIN, POLLUTANTS, Run, pin_body, pin_cmd  # noqa: E402
from test_wear_fields import TRIPINFO_PIN  # noqa: E402
from test_wear_sim import close  # noqa: E402

TS = 1.0
DIESEL = synthetic.DIESEL_62
MIX = synthetic.HOTELLING_MIX[2]
EV_MIX = synthetic.HOTELLING_MIX[9]
# what each emission-output attribute is per hotelling opMode in condition 0, per unit of co2 mg/s (synthetic.py)
MULTIPLE = {"CO2": 1.0, "CO": 2.0, "HC": 3.0, "NOx": 4.0, "PMx": 5.0}


def hotel_rate(p, mix=MIX, cond_scale=1.0, electric=False, pm10=False):
    """the hotelling value of emission-output attribute p (mg/s, Wh/s) for the mix in a condition"""
    total = 0.0
    for m, ratio in zip(synthetic.HOTELLING_MODES, synthetic.HOTELLING_PM10):
        f = mix[m]
        energy = (synthetic.HOTELLING_SHORE_KJH if m == 203 else 3600.0 * (synthetic.HOTELLING_BASE + m)) * cond_scale
        if p == "electricity":
            # shore power (203) is electricity for every truck; an electric truck's other modes too
            total += f * energy / 3.6 / 3600.0 if m == 203 or electric else 0.0
        elif p == "fuel":
            total += 0.0 if electric else f * energy / synthetic.ENERGY_CONTENT / 3.6
        elif p == "CO2" and electric:
            pass
        else:
            total += (f * MULTIPLE[p] * (synthetic.HOTELLING_BASE + m) * cond_scale
                      * (ratio if p == "PMx" and pm10 else 1.0))
    return total


def truck(vid, cls, stop, pos, depart=0, tid=None):
    """vehicle vid of type tid (the class's) departs standing 10 m before pos and stops there; stop holds the stop's
    attributes (duration="...", until="..."). The approach is gentle (decel 0.3), so the vehicle stands in idle."""
    return ('  <vehicle id="%s" type="%s" route="r" depart="%s" departSpeed="0" departPos="%s">\n'
            '    <stop lane="e_0" endPos="%s" %s/>\n  </vehicle>\n'
            % (vid, tid or "t" + cls, depart, pos - 10, pos, stop))


def vtypes(*classes, extra=""):
    types = "".join('  <vType id="t%s" emissionClass="MOVES/%s" maxSpeed="15" accel="3" decel="0.3" sigma="0" '
                    'minGap="2" length="4">%s</vType>\n' % (c, c, extra) for c in classes)
    return types + '  <route id="r" edges="e"/>\n'


class TestHotellingSim(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        need_binaries()
        cls.tmp = tempfile.mkdtemp(prefix="moves_hotelling_")
        # every hour condition 0: a long stop does not cross into another condition
        cls.uni = os.path.join(cls.tmp, "uni")
        synthetic.write(cls.uni, uniform=True)
        # hour 0 condition 0, hours 1-23 condition 1 (x10)
        cls.hourly = os.path.join(cls.tmp, "hourly")
        synthetic.write(cls.hourly)
        # a directory with wear tables but no hotelling tables
        cls.old = os.path.join(cls.tmp, "old")
        synthetic.write(cls.old, uniform=True, hotelling=False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- helpers -------------------------------------------------------------------------------------------

    def cmd(self, name, body, end, data, step, extra, add=""):
        prefix = os.path.join(self.tmp, name)
        with open(prefix + ".rou.xml", "w") as f:
            f.write('<routes>\n%s</routes>\n' % body)
        with open(prefix + ".add.xml", "w") as f:
            f.write('<additional>\n  <edgeData id="ed" type="emissions" file="%s"/>\n%s</additional>\n'
                    % (prefix + ".edgedata.xml", add))
        return prefix, [SUMO, "-n", FLAT_NET, "-r", prefix + ".rou.xml", "-a", prefix + ".add.xml", "--moves-path",
                        data, "--step-length", str(step), "--emission-output", prefix + ".emission.xml",
                        "--emission-output.precision", "6", "--precision", "6",
                        "--tripinfo-output", prefix + ".tripinfo.xml", "--tripinfo-output.write-unfinished",
                        "--stop-output", prefix + ".stops.xml", "--device.emissions.probability", "1",
                        "--no-step-log", "--seed", "1", "-e", str(end)] + list(extra)

    def sumo(self, name, body, end, data=None, step=TS, extra=(), check=True, add=""):
        prefix, cmd = self.cmd(name, body, end, data or self.uni, step, extra, add)
        run = Run(run_to_end(cmd), prefix)
        run.prefix = prefix
        if check:
            self.assertEqual(run.returncode, 0, run.stdout)
        return run

    def inside(self, run, veh, margin=1.0):
        """the emission-output rows of veh strictly inside its stop (margin seconds from either end: the approach's
        mode is held to the next whole second, and the stop's first and last steps are latch edges)"""
        started, ended = run.stops[veh]
        rows = [(t, e) for t, e in run.rows[veh] if started + margin <= t <= ended - margin]
        self.assertGreater(len(rows), 0, "%s never stood" % veh)
        return rows

    def assert_rows(self, rows, want, what):
        for t, e in rows:
            for p in POLLUTANTS:
                self.assertAlmostEqual(e[p], want[p], delta=2e-6 + 1e-9 * abs(want[p]),
                                       msg="%s: %s at t=%g" % (what, p, t))

    def hotel(self, **kw):
        return {p: hotel_rate(p, **kw) for p in POLLUTANTS}

    # ---- the rule ------------------------------------------------------------------------------------------

    def test_threshold_boundary(self):
        # the rule is "at least the threshold": a stop planned for 3599 s is engine off (every quantity 0), one of
        # 3600 s hotels for the whole stop (CO2 0.5 * 3200 + 0.25 * 3201 + 0.25 * 3203 = 3201 mg/s); an off-by-one
        # would drop or add an hour of hotelling for every truck planned at exactly the threshold
        body = (vtypes(DIESEL) + truck("short", DIESEL, 'duration="3599"', 100)
                + truck("long", DIESEL, 'duration="3600"', 1100))
        run = self.sumo("boundary", body, 3700)
        self.assert_rows(self.inside(run, "short"), {p: 0.0 for p in POLLUTANTS}, "3599 s")
        long = self.inside(run, "long")
        self.assertGreater(len(long), 3590)
        self.assertEqual(hotel_rate("CO2"), 3201.0)
        self.assert_rows(long, self.hotel(), "3600 s")
        # the tripinfo device has the hotelling too (the stop is more than 99 % of the trip's CO2)
        self.assertGreater(run.trip["long"]["CO2"], 3201.0 * 3590)

    def test_gasoline_62_long_stop_is_engine_off(self):
        # MOVES has no hotelling mix for a gasoline combination truck: its long stop stays engine off
        body = vtypes(synthetic.GASOLINE_62) + truck("g", synthetic.GASOLINE_62, 'duration="5000"', 100)
        run = self.sumo("gas62", body, 5100)
        self.assert_rows(self.inside(run, "g"), {p: 0.0 for p in POLLUTANTS}, "gasoline 62")

    def test_non_62_class_unaffected(self):
        # only source type 62 hotels: a passenger car and an electric passenger car keep the engine-off zero
        body = (vtypes(synthetic.GASOLINE, synthetic.ELECTRIC) + truck("g", synthetic.GASOLINE, 'duration="5000"', 100)
                + truck("e", synthetic.ELECTRIC, 'duration="5000"', 1100))
        run = self.sumo("non62", body, 5100)
        for v in ("g", "e"):
            self.assert_rows(self.inside(run, v), {p: 0.0 for p in POLLUTANTS}, v)

    def test_condition_switches_during_stop(self):
        # the rates follow the hour's condition during the stop: hour 0 is condition 0 (3201 mg/s), from 3600 s on
        # condition 1 (x10), switched at the step that begins the hour (no smoothing, no rate frozen at the begin)
        body = vtypes(DIESEL) + truck("v", DIESEL, 'duration="5000"', 100)
        run = self.sumo("hourly", body, 5100, data=self.hourly)
        rows = self.inside(run, "v")
        before = [(t, e) for t, e in rows if t < 3600]
        after = [(t, e) for t, e in rows if t >= 3600]
        self.assertGreater(len(before), 3580)
        self.assertGreater(len(after), 1300)
        self.assert_rows(before, self.hotel(), "hour 0")
        self.assert_rows(after, self.hotel(cond_scale=10.0), "hour 1")

    def test_decision_frozen_and_unknown_duration_is_engine_off(self):
        # the decision is taken once, from the planned duration latched at the stop's begin: a TraCI change of the
        # duration during the stop neither starts nor ends hotelling ('a' 3600 s cut to 1000 s keeps hotelling to
        # its end, 'b' 1000 s extended to 5000 s stays engine off). A stop without a planned duration (triggered:
        # SUMO latches none, so its engine is never switched off) never hotels; it idles.
        import traci
        body = (vtypes(DIESEL) + truck("a", DIESEL, 'duration="3600"', 100) + truck("b", DIESEL, 'duration="1000"', 600)
                + truck("t", DIESEL, 'triggered="person" parking="false"', 1600))
        prefix, cmd = self.cmd("frozen", body, 5200, self.uni, TS, ())
        start_traci(cmd, "frozen", prefix + ".log")
        conn = traci.getConnection("frozen")
        try:
            while conn.simulation.getTime() < 5200 - TS / 2:
                conn.simulationStep()
                if round(conn.simulation.getTime()) == 100:
                    conn.vehicle.setStop("a", "e", 100, 0, 1000.)
                    conn.vehicle.setStop("b", "e", 600, 0, 5000.)
        finally:
            with contextlib.suppress(Exception):
                conn.close()
        run = Run(types.SimpleNamespace(stdout="", returncode=0), prefix)
        a_start, a_end = run.stops["a"]
        b_start, b_end = run.stops["b"]
        self.assertLess(a_end - a_start, 1100, "the TraCI change did not shorten 'a'")
        self.assertGreater(b_end - b_start, 4900, "the TraCI change did not extend 'b'")
        self.assert_rows(self.inside(run, "a"), self.hotel(), "a: shortened")
        self.assert_rows(self.inside(run, "b"), {p: 0.0 for p in POLLUTANTS}, "b: extended")
        trig = [(t, e) for t, e in run.rows["t"] if t > 100]
        self.assertGreater(len(trig), 5000)
        self.assertEqual({e["CO2"] for t, e in trig}, {1.0}, "a triggered stop idles (running opMode 1)")

    def test_ev_62_shore_power_to_elec(self):
        # an electric truck hotels on shore power only (203 0.8, 204 0.2): 0.8 * 36000 kJ/h at the plug,
        # 2.222 Wh/s of electricity and no CO2 or fuel; 204 (everything off) adds nothing
        body = vtypes(synthetic.ELECTRIC_62) + truck("e", synthetic.ELECTRIC_62, 'duration="5000"', 100)
        run = self.sumo("ev62", body, 5100)
        want = self.hotel(mix=EV_MIX, electric=True)
        self.assertAlmostEqual(want["electricity"], 0.8 * 36000 / 3.6 / 3600, delta=1e-12)
        self.assertEqual((want["CO2"], want["fuel"]), (0.0, 0.0))
        self.assert_rows(self.inside(run, "e"), want, "electric 62")
        # the diesel truck's 203 share is electricity too
        self.assertAlmostEqual(hotel_rate("electricity"), 0.25 * 36000 / 3.6 / 3600, delta=1e-12)

    def test_parking_and_lane_stop_both_qualify(self):
        # a lane stop and a parking both hotel. Off the road SUMO asks no model while the vehicle is parked (no
        # device, emission-output or TraCI value); the model is asked at the re-entry step, which still holds the
        # latched parking, and while the vehicle is blocked from leaving the parking (MSVehicleTransfer's idle
        # step): both hotel. 'b' stands in front of the parking's exit from 4005 s to 4105 s.
        import traci
        body = (vtypes(DIESEL) + truck("l", DIESEL, 'duration="4000"', 100)
                + truck("p", DIESEL, 'duration="4000" parking="true"', 600)
                + '  <vehicle id="b" type="t%s" route="r" depart="4005" departSpeed="0" departPos="597">\n'
                  '    <stop lane="e_0" endPos="600" duration="100"/>\n  </vehicle>\n' % DIESEL)
        prefix, cmd = self.cmd("parking", body, 4200, self.uni, TS, ())
        start_traci(cmd, "parking", prefix + ".log")
        conn = traci.getConnection("parking")
        blocked = []
        try:
            while conn.simulation.getTime() < 4200 - TS / 2:
                conn.simulationStep()
                t = conn.simulation.getTime()
                if 4020 < t < 4100 and "p" in conn.vehicle.getIDList() and conn.vehicle.getStopState("p") & 2:
                    blocked.append((t, conn.vehicle.getCO2Emission("p")))
        finally:
            with contextlib.suppress(Exception):
                conn.close()
        run = Run(types.SimpleNamespace(stdout="", returncode=0), prefix)
        self.assert_rows(self.inside(run, "l"), self.hotel(), "lane stop")
        self.assertGreater(len(blocked), 50, "'p' never waited to leave its parking")
        self.assertEqual({co2 for t, co2 in blocked}, {3201.0}, "blocked egress")
        started, ended = run.stops["p"]
        # the first call after the parking (its first blocked step) carries the parked period's mass (no consumer
        # asks while it is off the road), the other rows of the blocked steps are the hotelling rate
        reentry = [(t, e) for t, e in run.rows["p"] if started < t < ended]
        lump = [t for t, e in reentry if e["CO2"] > 1e6]
        self.assertEqual(len(lump), 1, "the parked period is not booked in one second")
        self.assertGreater(len(reentry), 50, "no rows of the blocked steps inside the parking")
        self.assert_rows([(t, e) for t, e in reentry if t not in lump], self.hotel(), "blocked")
        # the parked period nobody asked about is booked at the first call after it (here the first
        # blocked step), so the device has hotelling for the whole time the truck held its parking, blocked steps
        # included: the engine-off period, from the step after the one the stop is reached in (SUMO latches the stop
        # at that step's end) to the re-entry step, whose insertion after a blocked egress already releases it
        # (its row is the running idle, CO2 1). The control is the same run with hotelling switched off by the
        # threshold.
        control = self.sumo("parking_control", body, 4200, extra=["--moves-hotelling-threshold", "1e9"])
        self.assertEqual(run.rows["p"][[t for t, e in run.rows["p"]].index(ended)][1]["CO2"], 1.0)
        extra = run.trip["p"]["CO2"] - control.trip["p"]["CO2"]
        want = 3201.0 * (ended - started - TS)
        self.assertTrue(close(extra, want), "%r vs %r" % (extra, want))

    # ---- off-road parking ----------------------------------------------------------------------------------

    def parking_area(self, name, end, data, step, threshold="3600"):
        """'v' (diesel 62) parks 7200 s in a parkingArea off the road and then drives off to the end of the edge"""
        body = (vtypes(DIESEL) + '  <vehicle id="v" type="t%s" route="r" depart="0" departSpeed="0" departPos="90">\n'
                '    <stop parkingArea="pa" duration="7200"/>\n  </vehicle>\n' % DIESEL)
        return self.sumo(name, body, end, data=data, step=step, extra=["--moves-hotelling-threshold", threshold],
                         add='  <parkingArea id="pa" lane="e_0" startPos="90" endPos="120" roadsideCapacity="2"/>\n')

    def parked_extra(self, name, data, step):
        """the parking run and its control (hotelling switched off by the threshold): the tripinfo CO2 difference,
        the emission-output rows' difference (mg, the rows times the step) and the parking's (started, ended)"""
        run = self.parking_area(name, 7600, data, step)
        control = self.parking_area(name + "_control", 7600, data, step, threshold="1e9")
        trip = run.trip["v"]["CO2"] - control.trip["v"]["CO2"]
        rows = sum(e["CO2"] for t, e in run.rows["v"]) - sum(e["CO2"] for t, e in control.rows["v"])
        return trip, rows * step, run.stops["v"], run

    def test_parking_hotelling_booked_at_reentry(self):
        # a truck parked 2 h off the road is asked by no consumer while it is parked; its hotelling (7200 s x 3201
        # mg/s) is booked at its re-entry and spread over the re-entry second, so the tripinfo has all of it and
        # the emission-output has it in the rows around the re-entry (and nowhere during the parking)
        trip, rows, (started, ended), run = self.parked_extra("pa1", self.uni, TS)
        self.assertEqual(ended - started, 7200.0)
        self.assertTrue(close(trip, 7200 * 3201.0, 1e-9), "%r" % trip)
        self.assertTrue(close(rows, 7200 * 3201.0, 1e-9), "%r" % rows)
        lump = [(t, e["CO2"]) for t, e in run.rows["v"] if e["CO2"] > 1e6]
        self.assertEqual(len(lump), 1, lump)
        self.assertTrue(ended <= lump[0][0] < ended + 1, lump)

    def test_parking_hotelling_across_hour_boundary(self):
        # the parked period is booked hour by hour with each hour's condition: hour 0 (condition 0) up to 3600 s,
        # condition 1 (x10) after it. The device's hotelling is the engine-off period, the stop's steps shifted by
        # one ([started + step, ended + step): SUMO latches the stop after the step it is reached). The
        # emission-output row of the re-entry step (inserted from the parking, no updateState before it) still has
        # the condition of the hour the truck parked in, one step at condition 0 instead of 1 (class comment).
        trip, rows, (started, ended), run = self.parked_extra("pa_hourly", self.hourly, TS)
        want = 3201.0 * (3600 - started - TS) + 32010.0 * (ended + TS - 3600)
        self.assertTrue(close(trip, want, 1e-9), "%r vs %r" % (trip, want))
        stale = (32010.0 - 3201.0) * TS
        self.assertTrue(close(rows, want - stale, 1e-9), "%r vs %r" % (rows, want - stale))

    def test_parking_hotelling_at_step_0_3_and_2_s(self):
        # a step that does not divide 1 s (0.3) and one above it (2): the re-entry second is shared by the steps
        # overlapping it, which still sum to the whole parked hotelling (at 0.3 s over several rows; at 2 s the one
        # step that holds the second carries all of it)
        for step, spread in ((0.3, True), (2.0, False)):
            with self.subTest(step=step):
                trip, rows, (started, ended), run = self.parked_extra("pa%s" % step, self.uni, step)
                self.assertAlmostEqual(ended - started, 7200.0, delta=1e-6)
                self.assertTrue(close(trip, 7200 * 3201.0, 1e-9), "%r" % trip)
                self.assertTrue(close(rows, 7200 * 3201.0, 1e-9), "%r" % rows)
                lump = [t for t, e in run.rows["v"] if e["CO2"] > 1e6]
                self.assertEqual(len(lump) > 1, spread, lump)
        # at 2 s across the hour boundary the off period is the engine-off one, the stop's steps shifted by one step
        # ([started + 2, ended + 2) = [14, 7214)), each hour with its condition: a booking per whole second or per
        # 1 s of step would give another total
        trip, rows, (started, ended), run = self.parked_extra("pa2_hourly", self.hourly, 2.0)
        self.assertEqual((started + 2.0, ended + 2.0), (14.0, 7214.0))
        want = 3201.0 * (3600 - 14) + 32010.0 * (7214 - 3600)
        self.assertTrue(close(trip, want, 1e-9), "%r vs %r" % (trip, want))

    def test_one_blocked_step_leaving_a_parking_starts_a_fresh_history(self):
        # the gap rule: a call more than 1.5 s after the last one (a teleport, a parking) clears the
        # history, and only a vehicle whose calls keep that spacing (a slow trajectory) has rows more than 1 s apart.
        # A car whose exit from a parkingArea is held up by a truck for exactly one step (car duration 590: a
        # blocked call at 613 s, the next at 615 s, re-entered at 614 s without a call) must not take the parking's
        # absence as its spacing: its 2 s gap after the blocked step clears the history again, as for a car blocked
        # one step longer (589: calls at 612, 613, 615), with no "rows more than 1 s apart" warning. Its rows from
        # the exit on are those of that fresh history. Hotelling is off (threshold 1e9): only the gap rule counts.
        def run(duration):
            body = (vtypes(DIESEL, synthetic.GASOLINE)
                    + '  <vehicle id="t" type="t%s" route="r" depart="0" departSpeed="0" departPos="90">\n'
                      '    <stop parkingArea="pa" duration="600"/>\n  </vehicle>\n'
                      '  <vehicle id="c" type="t%s" route="r" depart="0" departSpeed="0" departPos="80">\n'
                      '    <stop parkingArea="pa" duration="%d"/>\n  </vehicle>\n'
                    % (DIESEL, synthetic.GASOLINE, duration))
            return self.sumo("blocked%d" % duration, body, 800,
                             extra=["--moves-hotelling-threshold", "1e9"],
                             add='  <parkingArea id="pa" lane="e_0" startPos="90" endPos="120" '
                                 'roadsideCapacity="2"/>\n')
        one, two = run(590), run(589)
        self.assertEqual(one.stops["c"], two.stops["c"])
        self.assertNotIn("1 s apart", one.stdout)
        self.assertNotIn("1 s apart", two.stdout)
        ended = one.stops["c"][1]
        after = [(t, e) for t, e in one.rows["c"] if t >= ended]
        self.assertGreater(len(after), 30)
        self.assertEqual(after, [(t, e) for t, e in two.rows["c"] if t >= ended])

    def test_until_only_stop_qualifies(self):
        # an until-only stop has a planned duration (SUMO latches until - arrival at the stop's begin,
        # the value isOff() compares), so one planned for 3600 s or more hotels and a shorter one is engine off
        body = (vtypes(DIESEL) + truck("long", DIESEL, 'until="4000"', 100)
                + truck("short", DIESEL, 'until="3000"', 1100))
        run = self.sumo("until", body, 4100)
        self.assert_rows(self.inside(run, "long"), self.hotel(), "until 4000")
        self.assert_rows(self.inside(run, "short"), {p: 0.0 for p in POLLUTANTS}, "until 3000")

    def test_restart_start_still_booked(self):
        # hotelling replaces the stop's emissions, not the restart: driving off after the stop books one start with
        # the measured soak (5000 s: opMode 104, 60-90 min; CO2 104 g in condition 0), as without hotelling. A data
        # directory whose start values are 0 is the control.
        zero = os.path.join(self.tmp, "zero")
        synthetic.write(zero, uniform=True, start_scale=0.0)
        body = vtypes(DIESEL) + truck("v", DIESEL, 'duration="5000"', 100)
        with_start = self.sumo("restart", body, 5100)
        without = self.sumo("restart0", body, 5100, data=zero)
        self.assertAlmostEqual(with_start.trip["v"]["CO2"] - without.trip["v"]["CO2"], 104000.0, delta=1e-3)
        self.assertGreater(without.trip["v"]["CO2"], 3201.0 * 4990, "the stop hotels in both")

    def test_hotelling_pm_in_exhaust_component(self):
        # hotelling PM is exhaust (PMx_exhaust_abs), not brake or tire; with --moves-pm-size 10 each opMode's PM2.5
        # is scaled by its own pm10.csv ratio (hotelling_200/201/203: 3, 5, 7), and brake and tire stay the
        # standing rates (501: 1501 mg/s, 400: 2400 mg/s) on the lane
        body = vtypes(DIESEL) + truck("v", DIESEL, 'duration="5000"', 100)
        run = self.sumo("pm", body, 5100, extra=["--moves-pm", "total"])
        standing = synthetic.BRAKE_BASE + 501 + synthetic.TIRE_BASE + 400
        self.assertEqual({e["PMx"] for t, e in self.inside(run, "v")}, {hotel_rate("PMx") + standing})
        with open(run.prefix + ".tripinfo.xml") as f:
            em = re.search(r'<emissions [^>]*', f.read()).group(0)
        exhaust = float(re.search(r'PMx_exhaust_abs="([^"]*)"', em).group(1))
        self.assertGreater(exhaust, hotel_rate("PMx") * 4990)
        pm10 = self.sumo("pm10", body, 5100, extra=["--moves-pm-size", "10"])
        want = hotel_rate("PMx", pm10=True)
        self.assertEqual(want, 5 * (0.5 * 3200 * 3 + 0.25 * 3201 * 5 + 0.25 * 3203 * 7))
        self.assertEqual({e["PMx"] for t, e in self.inside(pm10, "v")}, {want})

    def test_step_0_3_and_2_s(self):
        # hotelling is a rate per second booked per step: a step that does not divide 1 s (0.3) and one above it (2)
        # give every row inside the stop the rate and the device the same stop total as 1 s steps (up to the
        # stop's edge steps). The simulation ends during the stop.
        body = vtypes(DIESEL) + truck("v", DIESEL, 'duration="5000"', 100)
        totals = {}
        for step in (1.0, 0.3, 2.0):
            run = self.sumo("step%s" % step, body, 2000, step=step)
            self.assertNotIn("v", run.stops, "the stop is still going on")
            rows = [(t, e) for t, e in run.rows["v"] if t >= 20]
            self.assertGreater(len(rows), 1900 / step)
            self.assert_rows(rows, self.hotel(), "step %s" % step)
            totals[step] = run.trip["v"]["CO2"]
        for step in (0.3, 2.0):
            self.assertAlmostEqual(totals[step], totals[1.0], delta=3201.0 * 2.5,
                                   msg="step %s: %r vs %r" % (step, totals[step], totals[1.0]))

    # ---- data directories and options ----------------------------------------------------------------------

    def test_old_datadir_qualifying_stop_errors(self):
        # a directory without hotelling tables cannot tell whether a type-62 truck hotels: a qualifying stop
        # stops the run naming the vehicle, the missing file, the directory, the importer and the threshold that
        # keeps every stop engine off; shorter stops run as before. Which fuels have a mix is in the missing
        # table, so a gasoline 62 truck (no mix once imported) is refused too, and the message says so. The error
        # names the vehicle on the road and when it is first asked after an off-road parking it could not leave
        # (MSVehicleTransfer's blocked step: 'b' stands in front of the exit, as in
        # test_parking_and_lane_stop_both_qualify).
        parked = ('  <vehicle id="p" type="t%s" route="r" depart="0" departSpeed="0" departPos="590">\n'
                  '    <stop lane="e_0" endPos="600" duration="4000" parking="true"/>\n  </vehicle>\n'
                  '  <vehicle id="b" type="t%s" route="r" depart="4005" departSpeed="0" departPos="597">\n'
                  '    <stop lane="e_0" endPos="600" duration="100"/>\n  </vehicle>\n' % (DIESEL, DIESEL))
        for name, cls, body in (("v", DIESEL, truck("v", DIESEL, 'duration="4000"', 100)),
                                ("g", synthetic.GASOLINE_62, truck("g", synthetic.GASOLINE_62, 'duration="4000"', 100)),
                                ("p", DIESEL, parked)):
            with self.subTest(vehicle=name):
                run = self.sumo("old_long_" + name, vtypes(cls) + body, 4200, data=self.old, check=False)
                self.assertNotEqual(run.returncode, 0, run.stdout)
                for text in ("Vehicle '%s'" % name, "hotelling.csv", self.old, "importer.py",
                             "--moves-hotelling-threshold 1e9", "every class of source type 62"):
                    self.assertIn(text, run.stdout)
        # the workaround it names runs (every stop engine off)
        body = vtypes(DIESEL) + truck("v", DIESEL, 'duration="4000"', 100)
        self.assert_rows(self.inside(self.sumo("old_1e9", body, 4100, data=self.old,
                                               extra=["--moves-hotelling-threshold", "1e9"]), "v"),
                         {p: 0.0 for p in POLLUTANTS}, "old directory, threshold 1e9")
        short = vtypes(DIESEL) + truck("v", DIESEL, 'duration="1000"', 100)
        self.assert_rows(self.inside(self.sumo("old_short", short, 1100, data=self.old), "v"),
                         {p: 0.0 for p in POLLUTANTS}, "old directory, 1000 s")

    def test_mix_over_one_in_data_dir_is_an_error(self):
        # a hand-edited hotelling_mix.csv whose fractions of one class sum to over 1 would book more than an hour of
        # hotelling emissions per hour parked: the run stops at load, naming the file and the class. A sum of
        # 1 + 1e-12 (rounding in the file) still loads, as the importer allows it.
        body = vtypes(DIESEL) + truck("v", DIESEL, 'duration="100"', 100)
        for name, excess, ok in (("mix_over_one", 0.1, False), ("mix_rounding", 1e-12, True)):
            with self.subTest(name=name):
                data = os.path.join(self.tmp, name)
                shutil.copytree(self.uni, data)
                path = os.path.join(data, "hotelling_mix.csv")
                with open(path) as f:
                    rows = [line.split(",") for line in f.read().splitlines()]
                mine = [r for r in rows[1:] if r[0] == DIESEL]
                total = sum(float(r[2]) for r in mine)
                for r in mine:
                    if r[1] == "204":   # engine off takes the rest: make the sum 1 + excess
                        r[2] = repr(float(r[2]) + 1.0 + excess - total)
                with open(path, "w") as f:
                    f.write("".join(",".join(r) + "\n" for r in rows))
                run = self.sumo(name, body, 200, data=data, check=ok)
                if not ok:
                    # sumo's vType parser reports a class that fails to load only as "doesn't exist": the loader
                    # writes its own reason, which must be in sumo's output
                    self.assertNotEqual(run.returncode, 0, run.stdout)
                    for text in ("hotelling_mix.csv", DIESEL, "over 1"):
                        self.assertIn(text, run.stdout)

    def test_load_errors_show_their_reason_in_sumo(self):
        # an older load error (a header the importer no longer writes) and a missing --moves-path used to surface
        # only as "emissionClass ... doesn't exist"
        bad = os.path.join(self.tmp, "bad_header")
        shutil.copytree(self.uni, bad)
        path = os.path.join(bad, "hotelling_mix.csv")
        with open(path) as f:
            text = f.read()
        with open(path, "w") as f:
            f.write(text.replace("class,opMode,fraction", "class,mode,fraction", 1))
        body = vtypes(DIESEL) + truck("v", DIESEL, 'duration="100"', 100)
        run = self.sumo("bad_header", body, 200, data=bad, check=False)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("hotelling_mix.csv: expected the header", run.stdout)
        prefix, cmd = self.cmd("no_path", body, 200, self.uni, TS, ())
        i = cmd.index("--moves-path")
        no_path = cmd[:i] + cmd[i + 2:]
        # without SUMO_HOME (a SUMO_HOME of this checkout may hold a default data set) there is nothing to fall back to
        no_home = {k: v for k, v in os.environ.items() if k != "SUMO_HOME"}
        run = Run(run_to_end(no_path, no_home), prefix)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("no MOVES data directory is given", run.stdout)
        # the reason names both places a directory can come from
        self.assertIn("--moves-path", run.stdout)
        self.assertIn("$SUMO_HOME/data/emissions/MOVES", run.stdout)
        # a SUMO_HOME without data/emissions/MOVES is no fallback either
        empty = os.path.join(self.tmp, "empty_home")
        os.makedirs(empty)
        run = Run(run_to_end(no_path, dict(no_home, SUMO_HOME=empty)), prefix)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("$SUMO_HOME/data/emissions/MOVES", run.stdout)
        # errors of the class itself (not in the directory, or a running mode missing) are written the same way;
        # sumo's vType parser would otherwise only say that the emission class does not exist
        unknown = "62_47_2_1_1999"
        run = self.sumo("unknown_class", vtypes(unknown) + truck("v", unknown, 'duration="100"', 100), 200,
                        data=self.uni, check=False)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("Unknown MOVES class '%s'" % unknown, run.stdout)
        gap = os.path.join(self.tmp, "no_mode_22")
        synthetic.write(gap, uniform=True, drop_modes=(22,))
        run = self.sumo("no_mode_22", body, 200, data=gap, check=False)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("MOVES class '%s' in '%s' has no running rates for opMode 22" % (DIESEL, gap), run.stdout)

    def test_default_data_directory_under_sumo_home(self):
        # without --moves-path the model loads $SUMO_HOME/data/emissions/MOVES, as PHEMlight5 does for its data, so a
        # data set that ships with SUMO needs no option; an explicit --moves-path still wins
        home = os.path.join(self.tmp, "home")
        shutil.copytree(self.uni, os.path.join(home, "data", "emissions", "MOVES"))
        body = vtypes(DIESEL) + truck("v", DIESEL, 'duration="100"', 100)
        prefix, cmd = self.cmd("default_dir", body, 200, self.uni, TS, ())
        i = cmd.index("--moves-path")
        env = dict(os.environ, SUMO_HOME=home)   # the binary is given by its path, so SUMO_HOME does not find it
        run = Run(run_to_end(cmd[:i] + cmd[i + 2:], env), prefix)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertGreater(len(run.rows["v"]), 0)
        # --moves-path given: that directory is loaded, not the default one (a missing one is an error)
        missing = os.path.join(self.tmp, "missing_dir")
        run = Run(run_to_end(cmd[:i + 1] + [missing] + cmd[i + 2:], env), prefix)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn(missing, run.stdout)

    def test_threshold_option_respected(self):
        # --moves-hotelling-threshold 600: a 600 s stop hotels, a 599 s one is engine off (over the 300 s
        # shutOffStopDuration); a value that is not a non-negative number stops the run naming the option
        body = (vtypes(DIESEL) + truck("short", DIESEL, 'duration="599"', 100)
                + truck("long", DIESEL, 'duration="600"', 1100))
        run = self.sumo("threshold", body, 700, extra=["--moves-hotelling-threshold", "600"])
        self.assert_rows(self.inside(run, "short"), {p: 0.0 for p in POLLUTANTS}, "599 s")
        self.assert_rows(self.inside(run, "long"), self.hotel(), "600 s")
        for value in ("-1", "abc", "nan"):
            bad = self.sumo("threshold_bad", body, 700, extra=["--moves-hotelling-threshold", value], check=False)
            self.assertNotEqual(bad.returncode, 0, bad.stdout)
            self.assertIn("moves-hotelling-threshold", bad.stdout)

    def test_no_hotelling_stop_byte_identical(self):
        # a run without a qualifying stop gives the outputs of a directory without hotelling tables: the
        # emission-output pin of a run without starts (data/no_start.emission.xml) and the tripinfo pin of a
        # directory without wear tables (data/no_wear.tripinfo.xml, without the PM component fields; both written
        # with whole seconds sampled at their state) from a directory with the hotelling tables, and a truck's
        # 1000 s engine-off stop byte for byte as with a directory without hotelling tables (emission-output,
        # tripinfo, edge mean-data)
        rou = os.path.join(self.tmp, "pin.rou.xml")
        with open(rou, "w") as f:
            f.write('<routes>\n%s</routes>\n' % pin_body())
        out = os.path.join(self.tmp, "pin.emission.xml")
        trip = os.path.join(self.tmp, "pin.tripinfo.xml")
        hourly = os.path.join(self.tmp, "pin_data")
        synthetic.write(hourly)
        r = run_to_end(pin_cmd(rou, hourly, out) + ["--tripinfo-output", trip, "--tripinfo-output.write-unfinished"])
        self.assertEqual(r.returncode, 0, r.stdout)
        for path, pin, tag in ((out, PIN, "<emission-export"), (trip, TRIPINFO_PIN, "<tripinfos")):
            with open(path) as f:
                got = re.sub(r' PMx_(exhaust|brake|tire)_abs="[^"]*"', "", f.read())
            with open(pin) as f:
                want = f.read()
            self.assertEqual(got[got.index(tag):], want[want.index(tag):], pin)
        body = vtypes(DIESEL) + truck("v", DIESEL, 'duration="1000"', 100, depart=0.3) + truck(
            "s", DIESEL, 'duration="20"', 600)
        new = self.sumo("same_new", body, 1100, step=0.1, extra=["--moves-pm", "total"])
        old = self.sumo("same_old", body, 1100, data=self.old, step=0.1, extra=["--moves-pm", "total"])
        for suffix, tag in ((".emission.xml", "<emission-export"), (".tripinfo.xml", "<tripinfos"),
                            (".edgedata.xml", "<meandata")):
            with open(new.prefix + suffix) as f:
                got = f.read()
            with open(old.prefix + suffix) as f:
                want = f.read()
            self.assertEqual(got[got.index(tag):], want[want.index(tag):], suffix)


if __name__ == '__main__':
    unittest.main()
