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

# @file    test_stateful.py
# @author  Justin Stewart
# @date    2026-11-20

"""
The per-vehicle operating-mode state of the MOVES helper: bin/sumo runs a vehicle through a
speed trace that TraCI forces, and every emission consumer must see the mode of the whole second the step
belongs to. The fictional data directory of synthetic.py makes CO2 in mg/s equal the mode id (x10 in condition 1,
which is every hour but hour 0). Skipped when the binaries are not built.
"""
import contextlib
import io
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
# sumo only finds its schemas (and stops warning about it) with SUMO_HOME set
ENV = dict(os.environ, SUMO_HOME=REPO)
TOOLS = os.path.join(HERE, '..', '..', '..', '..', 'tools')
sys.path.insert(0, TOOLS)
sys.path.insert(0, HERE)
from emissions.moves.opmode import Physics, assign_modes, running_mode  # noqa: E402
import synthetic  # noqa: E402
from emissions.moves import fleet  # noqa: E402
import sumolib  # noqa: E402

# the binaries of this tree unless <NAME>_BINARY says otherwise (checkBinary also adds .exe on Windows)
BIN = os.path.join(REPO, 'bin')
SUMO = sumolib.checkBinary('sumo', BIN)
DRIVING_CYCLE = sumolib.checkBinary('emissionsDrivingCycle', BIN)
DUAROUTER = sumolib.checkBinary('duarouter', BIN)
SIM = os.path.join(HERE, 'sim')
MPH = 0.44704
PHYS = Physics(*synthetic.PHYSICS)
PAD = 4   # seconds the vehicle stands before the trace starts, so that the history is complete when it does
FLAT_NET = os.path.join(SIM, 'flat.net.xml')
TWO_NET = os.path.join(SIM, 'two.net.xml')   # in -> slow (943 m, 15 m/s) or fast (1700 m, 30 m/s) -> out
UP_NET = os.path.join(SIM, 'up.net.xml')   # the climb is exactly 90 m over 3000 m: 3 %
UP_GRADE = 3.0

# the mode ids that a trace can produce; a test that reads them back sees the right second's rule
TRACE_MPH = [0, 0.6, 3, 7, 12, 19, 26, 33, 40, 46, 51, 54, 54, 53, 51.8, 50.4, 48.9, 47.3, 45.6, 40, 33, 20, 10, 4,
             0.5, 0, 0, 8, 17, 28, 39, 45, 45, 45, 44, 43, 42, 41, 40, 39, 38]


def run_to_end(cmd, env=ENV):
    """Run a command to the end (with the environment env); (returncode, stdout and stderr together)."""
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, env=env)


def start_traci(cmd, label, log):
    """traci.start without its fixed one-second retry wait and its console noise: sumo's own output goes to the
    file log and the connection attempts poll every 0.1 s without printing."""
    import traci
    from sumolib.miscutils import getFreeSocketPort
    port = getFreeSocketPort()
    with open(log, "w") as out:
        proc = subprocess.Popen(cmd + ["--remote-port", str(port)], stdout=out, stderr=subprocess.STDOUT, env=ENV)
    with contextlib.redirect_stdout(io.StringIO()):
        traci.connect(port, numRetries=600, proc=proc, waitBetweenRetries=0.1, label=label)


def need_binaries():
    for b in (SUMO, DRIVING_CYCLE, DUAROUTER):
        if not os.path.exists(b):
            raise unittest.SkipTest("%s is not built (cmake --build ... --target sumo emissionsDrivingCycle duarouter)"
                                    % b)
    import traci  # noqa: F401


class TestStateful(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        need_binaries()
        cls.tmp = tempfile.mkdtemp(prefix="moves_stateful_")
        cls.data = os.path.join(cls.tmp, "data")
        synthetic.write(cls.data)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- helpers -------------------------------------------------------------------------------------------

    def close(self, got, want, msg=None):
        self.assertAlmostEqual(got, want, delta=1e-3 * max(1.0, abs(want)), msg=msg)

    def routes(self, name, depart="0", depart_speed="0", route_edges="e"):
        path = os.path.join(self.tmp, name + ".rou.xml")
        with open(path, "w") as f:
            f.write('<routes>\n'
                    '  <vType id="t" emissionClass="MOVES/%s" maxSpeed="60" accel="3" decel="9" '
                    'minGap="2" length="4"/>\n'
                    '  <route id="r" edges="%s"/>\n'
                    '  <vehicle id="v" type="t" route="r" depart="%s" departSpeed="%s"/>\n'
                    '</routes>\n' % (synthetic.GASOLINE, route_edges, depart, depart_speed))
        return path

    def sumo_cmd(self, net, rou, name, step="0.1", extra=()):
        self.emission_out = os.path.join(self.tmp, name + ".emission.xml")
        self.tripinfo = os.path.join(self.tmp, name + ".tripinfo.xml")
        return [SUMO, "-n", net, "-r", rou, "--moves-path", self.data, "--step-length", step,
                "--emission-output", self.emission_out, "--emission-output.precision", "6",
                "--tripinfo-output", self.tripinfo, "--device.emissions.probability", "1",
                "--no-step-log", "--seed", "1"] + list(extra)

    def rows(self):
        """[(time, co2)] of the emission-output, one row per step of the vehicle"""
        with open(self.emission_out) as f:
            text = f.read()
        out = []
        for m in re.finditer(r'<timestep time="([^"]+)">\s*<vehicle id="v"[^>]* CO2="([^"]+)"', text):
            out.append((float(m.group(1)), float(m.group(2))))
        return out

    def drive(self, net, speeds_at, name, step=0.1, begin=0.0, end=None, extra=(), depart="0", depart_speed="0",
              expect_after=0.0):
        """Run bin/sumo through TraCI. speeds_at(T) is the speed (m/s) the vehicle must have at time T; it is
        forced one step ahead so that getSpeed() at the begin of the step starting at T has that value.
        Returns [(time T after the step, getCO2Emission after the step)]."""
        import traci
        cmd = self.sumo_cmd(net, self.routes(name, depart, depart_speed), name, "%g" % step,
                            ["-b", "%g" % begin] + (["-e", "%g" % end] if end is not None else []) + list(extra))
        start_traci(cmd, name, os.path.join(self.tmp, name + ".log"))
        conn = traci.getConnection(name)
        got = []
        try:
            t = begin
            while end is None or t < end - 1e-9:
                if "v" in conn.vehicle.getIDList():
                    conn.vehicle.setSpeedMode("v", 0)
                    conn.vehicle.setSpeed("v", speeds_at(round(t + step, 6)))
                conn.simulationStep()
                t = round(t + step, 6)
                if "v" in conn.vehicle.getIDList():
                    got.append((t, conn.vehicle.getCO2Emission("v")))
                elif got:
                    break
        finally:
            conn.close()
        return got

    def trace_speeds(self, mph):
        """the speed in m/s at every whole second, PAD seconds of standing first"""
        return [0.0] * PAD + [m * MPH for m in mph]

    def reference(self, speeds_ms, grade_pct):
        s = math.atan(grade_pct / 100.0)
        return [running_mode(m) for m in assign_modes([v / MPH for v in speeds_ms], [s] * len(speeds_ms), PHYS)]

    # ---- tests ---------------------------------------------------------------------------------------------

    def check_trace(self, net, grade_pct, name):
        speeds = self.trace_speeds(TRACE_MPH)
        ref = self.reference(speeds, grade_pct)

        def at(T):
            return speeds[min(int(T + 1e-9), len(speeds) - 1)]
        end = len(speeds) - 1
        traci_values = self.drive(net, at, name, end=end)
        # TraCI reads after the step labelled T - 0.1, which moves the vehicle through the second ceil(T - 0.1) - 1
        # (the speed forced for T is the state written at T - 0.1); its consumers see that second's mode
        checked = 0
        for T, co2 in traci_values:
            k = int(math.ceil(T - 0.1 - 1e-6)) - 1
            if k >= PAD:
                self.close(co2, ref[k], "TraCI at %g: second %d" % (T, k))
                checked += 1
        self.assertGreater(checked, 10 * (len(speeds) - PAD - 2), "too few TraCI samples were checked")
        # the emission-output row t reports the same step: the second ceil(t) - 1
        out = self.rows()
        checked = 0
        for t, co2 in out:
            k = int(math.ceil(t - 1e-6)) - 1
            if k >= PAD:
                self.close(co2, ref[k], "emission-output at %g: second %d" % (t, k))
                checked += 1
        self.assertGreater(checked, 10 * (len(speeds) - PAD - 2), "too few emission-output rows were checked")
        # the trace has braking seconds that only the At1/At2 history can classify as mode 0
        self.assertIn(0, ref[PAD:], "the trace must contain the 3-second braking rule")
        for mode in set(ref[PAD:]):
            self.assertIn(mode, [round(c) for _, c in out], "mode %d never reported" % mode)

    def test_traci_trace_matches_reference(self):
        self.check_trace(FLAT_NET, 0.0, "flat")

    def test_traci_trace_matches_reference_uphill(self):
        # the slope reaches the state through getSlope(): 3 % moves the VSP bins and the At grade term
        self.check_trace(UP_NET, UP_GRADE, "up")

    def free_run(self, name, step, fcd_period=None):
        """Run bin/sumo without TraCI: vehicle "w" departs at 0 s, "m" at 3.35 s (inserted mid-second), both from
        standstill with sigma 0.5 on the flat road, so they accelerate unevenly and dawdle; w brakes for a stop and
        drives off again (modes 0, 1, 12-16, 21+), m dawdles at 8 m/s (the low-speed coast, 11). Returns
        ({id: [(row time, CO2)]} of the emission-output, {id: [(time, speed m/s)]} of the fcd-output)."""
        rou = os.path.join(self.tmp, name + ".rou.xml")
        with open(rou, "w") as f:
            f.write('<routes>\n'
                    '  <vType id="t" emissionClass="MOVES/%s" maxSpeed="30" accel="2.6" decel="4.5" sigma="0.5"/>\n'
                    '  <vType id="s" emissionClass="MOVES/%s" maxSpeed="8" accel="2.6" decel="4.5" sigma="0.5"/>\n'
                    '  <route id="r" edges="e"/>\n'
                    '  <vehicle id="w" type="t" route="r" depart="0" departSpeed="0">\n'
                    '    <stop lane="e_0" endPos="1000" duration="5"/>\n  </vehicle>\n'
                    '  <vehicle id="m" type="s" route="r" depart="3.35" departSpeed="0"/>\n'
                    '</routes>\n' % (synthetic.GASOLINE, synthetic.GASOLINE))
        fcd = os.path.join(self.tmp, name + ".fcd.xml")
        extra = ["--fcd-output", fcd, "--precision", "6", "-e", "200"]
        if fcd_period is not None:
            extra += ["--device.fcd.period", fcd_period]
        r = run_to_end(self.sumo_cmd(FLAT_NET, rou, name, step, extra))
        self.assertEqual(r.returncode, 0, r.stdout)

        def per_vehicle(path, attr):
            out = {}
            for ts in ET.parse(path).getroot().iter("timestep"):
                for v in ts.iter("vehicle"):
                    out.setdefault(v.get("id"), []).append((float(ts.get("time")), float(v.get(attr))))
            return out
        return per_vehicle(self.emission_out, "CO2"), per_vehicle(fcd, "speed")

    def whole_second_modes(self, fcd_rows, offset=0.0):
        """{second k: running mode of opmode.py over the vehicle's fcd speeds at k + offset, k whole}"""
        speeds = {round(t, 6): v for t, v in fcd_rows}
        secs = [round(t) for t, _ in fcd_rows if abs(t - round(t)) < 1e-6 and round(t + offset, 6) in speeds]
        mph = [speeds[round(k + offset, 6)] / MPH for k in secs]
        return dict(zip(secs, [running_mode(m) for m in assign_modes(mph, [0.0] * len(mph), PHYS)]))

    def test_free_run_rows_carry_the_mode_of_their_whole_second(self):
        # Without TraCI forcing the speed changes every step. The step labelled t moves the vehicle to its state at
        # t (fcd and emission-output row t), so the rows (k, k + 1] belong to the whole second k whose state is the
        # fcd row k: each of them must carry opmode.py's mode of the vehicle's 1 Hz fcd at k, the trace a downstream
        # consumer reads at whole seconds. A model that sampled the speed one step early (the state at k - 0.1) or
        # skipped the insertion second disagrees with it on many seconds, which is the bias the cross-check found.
        rows, fcd = self.free_run("free01", "0.1", fcd_period="1")
        _, fcd_all = self.free_run("free01all", "0.1")
        # the insertion steps: the first fcd row of each vehicle
        self.assertEqual(fcd_all["w"][0][0], 0.0)
        self.assertNotAlmostEqual(fcd_all["m"][0][0] % 1.0, 0.0, places=3, msg="m must be inserted mid-second")
        checked = 0
        modes = set()
        early_mismatch = 0
        for vid in ("w", "m"):
            ref = self.whole_second_modes(fcd[vid])
            early = self.whole_second_modes(fcd_all[vid], -0.1)
            by_second = {}
            for t, co2 in rows[vid]:
                by_second.setdefault(int(math.ceil(t - 1e-6)) - 1, []).append((t, co2))
            for k, sec_rows in sorted(by_second.items()):
                if len(sec_rows) != 10 or k not in ref:
                    continue   # the insertion and the arrival second have no full set of rows
                for t, co2 in sec_rows:
                    self.close(co2, ref[k], "%s row %g: second %d" % (vid, t, k))
                checked += 1
                modes.add(ref[k])
                if k in early and early[k] != ref[k]:
                    early_mismatch += 1
            if vid == "w":
                # w is inserted at the whole second 0, which is sampled: second 1 accelerates (13), with second 0
                # unsampled it would have dv = 0 (12)
                self.assertEqual(ref[1], 13)
                self.assertEqual({round(c) for t, c in by_second[1]}, {13})
        self.assertGreaterEqual(checked, 30)
        self.assertIn(0, modes, "the run must brake")
        self.assertTrue({11, 12, 13, 14, 15, 16} <= modes, modes)
        self.assertTrue(any(m >= 21 for m in modes), modes)
        # control: the modes of the state one step early differ on many of these seconds, so the check above sees it
        self.assertGreaterEqual(early_mismatch, 10)

    def test_free_run_rows_at_one_second_steps(self):
        # at 1 s steps the row t carries the mode of the whole second t - 1 (its state is the fcd row t - 1)
        rows, fcd = self.free_run("free1", "1")
        checked = 0
        for vid in ("w", "m"):
            ref = self.whole_second_modes(fcd[vid])
            for t, co2 in rows[vid]:
                k = int(round(t)) - 1
                if k in ref:
                    self.close(co2, ref[k], "%s row %g" % (vid, t))
                    checked += 1
        self.assertGreaterEqual(checked, 60)

    def test_device_total_equals_emission_output_sum(self):
        # an unforced vehicle accelerates and cruises: the device sums notifyMove emissions inside executeMove, the
        # output writes at the end of the step, both must use the same m_k. The row of the insertion step (no
        # executeMove, so the device does not count it) and the arrival step (no row) are the two ends that cannot be
        # compared.
        cmd = self.sumo_cmd(FLAT_NET, self.routes("dev", depart_speed="0"), "dev", "0.1", ["-e", "400"])
        r = run_to_end(cmd)
        self.assertEqual(r.returncode, 0, r.stdout)
        rows = self.rows()[1:]
        self.assertGreater(len(rows), 100)
        with open(self.tripinfo) as f:
            text = f.read()
        m = re.search(r'<emissions[^>]* CO2_abs="([^"]+)"', text)
        self.assertIsNotNone(m, text)
        last_arrival_step = float(m.group(1)) - sum(co2 for _, co2 in rows) * 0.1
        # the vehicle cruises at the lane's speed for the last seconds, flat and without any speed change, so the
        # arrival step is in the same mode as the row before it whether or not it begins on a whole second
        self.assertEqual(len(set(round(c) for _, c in rows[-20:])), 1, "the vehicle must cruise before it arrives")
        self.close(last_arrival_step, rows[-1][1] * 0.1, "arrival step")
        # more than a few modes appeared, so the sum really compares different seconds' modes
        self.assertGreater(len(set(round(c) for _, c in rows)), 2)

    def test_mid_second_insertion(self):
        # inserted at 0.5 s with 15 m/s: before the first whole second there is no sample, the mode is the one of
        # the current speed with dv = 0; the first sample (second 1, the state at 1 s) also has no earlier second, so
        # dv = 0 there. TraCI reads after the step labelled T - 0.1.
        ms = [15.0, 25.0, 30.0, 30.0, 20.0, 20.0]

        # at(T) is the state written at T - 0.1: 15 m/s up to the state at 0.9, ms[k] from the state at k on
        def at(T):
            return 15.0 if T < 1.0 + 1e-9 else ms[min(int(T + 1e-9), len(ms) - 1)]
        got = self.drive(FLAT_NET, at, "mid", end=5, depart="0.5", depart_speed="15")
        first = running_mode(assign_modes([ms[0] / MPH], [0.0], PHYS)[0])
        samples = ms[1:]
        ref = [running_mode(m) for m in assign_modes([v / MPH for v in samples], [0.0] * len(samples), PHYS)]
        seen = {}
        for T, co2 in got:
            if T <= 0.6 + 1e-9:
                continue   # the step in which the vehicle is inserted has no executeMove yet
            k = int(math.ceil(T - 0.1 - 1e-6)) - 1
            seen.setdefault(k, set()).add(round(co2))
        self.assertEqual(seen[0], {first})
        for k in range(1, 5):
            self.assertEqual(seen[k], {ref[k - 1]}, "second %d" % k)

    def test_step_length_not_dividing_second(self):
        # 0.3 s steps: the state at the first step at or after k is second k's sample, and the mode changes only in
        # the step after it: TraCI reads after the step labelled T - 0.3, which carries second floor(T - 0.6)
        speeds = self.trace_speeds(TRACE_MPH)
        ref = self.reference(speeds, 0.0)

        def at(T):
            return speeds[min(int(T + 1e-9), len(speeds) - 1)]
        got = self.drive(FLAT_NET, at, "step03", step=0.3, end=len(speeds) - 1)
        checked = 0
        for T, co2 in got:
            k = int(math.floor(T - 0.6 + 1e-6))
            if k >= PAD:
                self.close(co2, ref[k], "T=%g second %d" % (T, k))
                checked += 1
        self.assertGreater(checked, 30)
        # the one-time warning goes to the sumo output
        r = run_to_end(self.sumo_cmd(FLAT_NET, self.routes("w"), "w", "0.3", ["-e", "5"]))
        self.assertEqual(r.returncode, 0, r.stdout)
        warnings = [line for line in r.stdout.splitlines() if "divide" in line and "MOVES" in line]
        self.assertEqual(len(warnings), 1, r.stdout)

    def test_condition_hour_wraps(self):
        # hour 0 is condition 0 (rates x1), every other hour condition 1 (x10); a forced 15 m/s cruise is mode 22
        def run(name, offset, begin, end):
            got = self.drive(FLAT_NET, lambda T: 15.0, name, begin=begin, end=end, depart=str(begin),
                             depart_speed="15", extra=["--moves-time-offset", str(offset)])
            self.assertGreater(len(got), 8)
            return got
        # 82800 s is 23:00; simulation time 3600 s is midnight again; a step ending at T has begin time T - 0.1
        got = run("wrap", 82800, 3590, 3612)
        for T, co2 in got:
            if T <= 3590.1 + 1e-6:
                continue   # the insertion step has no executeMove yet
            if T <= 3600 + 1e-6:
                self.close(co2, 220.0, "T=%g hour 23" % T)
            else:
                self.close(co2, 22.0, "T=%g hour 0" % T)
        # a negative time of day wraps to hour 23
        for T, co2 in run("neg", -1800, 0, 12):
            if T > 0.1 + 1e-6:
                self.close(co2, 220.0, "T=%g hour -1 -> 23" % T)
        # and the time of day wraps after 24 h: 89400 + 590 s is hour 24, which is hour 0; at 600 s it is hour 1
        for T, co2 in run("day", 86400 + 3000, 590, 612):
            if T > 590.1 + 1e-6:
                self.close(co2, 22.0 if T <= 600 + 1e-6 else 220.0, "T=%g" % T)

    def test_router_without_params_uses_fallback(self):
        # Routing weights come from computeDefault(..., param=nullptr): no state, the stateless rule of hour 0. On the
        # two-route net the slow shorter road costs less CO2 and the fast longer one less time, so the emission
        # weight picks a different route than travel time does, and the expected one is computed here from the
        # reference operating-mode rule (CO2 in mg/s is the mode id): cost = (mode(v) + mode(v - a, a)) / 2 * time
        accel, sigma = 2.0, 0.5
        a = accel * sigma / 2.0

        def mode(v, dv):
            return running_mode(assign_modes([(v - dv) / MPH, v / MPH], [0.0, 0.0], PHYS)[1])
        lanes = {ln.get("id")[:-2]: (float(ln.get("length")), float(ln.get("speed")))
                 for ln in ET.parse(TWO_NET).getroot().iter("lane") if not ln.get("id").startswith(":")}
        cost = {e: (mode(v, 0.0) + mode(v - a, a)) / 2.0 * length / v for e, (length, v) in lanes.items()
                if e in ("slow", "fast")}
        time = {e: length / v for e, (length, v) in lanes.items() if e in ("slow", "fast")}
        self.assertLess(cost["slow"], cost["fast"])
        self.assertLess(time["fast"], time["slow"], "the net must make the emission and the time route differ")
        trips = os.path.join(self.tmp, "trips.rou.xml")
        with open(trips, "w") as f:
            f.write('<routes>\n  <vType id="t" emissionClass="MOVES/%s" accel="%g" sigma="%g"/>\n'
                    '  <trip id="a" type="t" depart="0" from="in" to="out"/>\n</routes>\n'
                    % (synthetic.GASOLINE, accel, sigma))

        def route(*extra):
            out = os.path.join(self.tmp, "routed.rou.xml")
            r = run_to_end([DUAROUTER, "-n", TWO_NET, "-r", trips, "-o", out, "--moves-path", self.data,
                            "--no-warnings"] + list(extra))
            self.assertEqual(r.returncode, 0, r.stdout)
            return ET.parse(out).getroot().find(".//route").get("edges").split()
        self.assertEqual(route("--weight-attribute", "CO2"), ["in", "slow", "out"])
        self.assertEqual(route(), ["in", "fast", "out"])   # the same trip by travel time: the weight is what moved it

    def test_coarse_step_keeps_history(self):
        # 2 s steps: one sample per step, 2 s apart. The gap rule must not clear the history (limit is
        # max(1.5 s, step + 0.5 s)), so the 3-sample braking rule can fire; the approximation warning appears once.
        mph = [40.0, 40.0, 38.5, 37.0, 35.5, 34.0, 32.5, 31.0]   # index i is the speed at time 2 i
        ms = [m * MPH for m in mph]
        ref = [running_mode(m) for m in assign_modes(mph[1:], [0.0] * (len(mph) - 1), PHYS)]
        self.assertIn(0, ref)

        def at(T):
            return ms[min(int(round(T / 2.0)), len(ms) - 1)]
        got = self.drive(FLAT_NET, at, "coarse", step=2.0, end=2.0 * len(mph), depart_speed=repr(ms[1]))
        checked = 0
        for T, co2 in got:
            i = int(round(T / 2.0)) - 2   # the step began at T - 2 = 2 (i + 1)
            if 0 <= i < len(ref):
                self.close(co2, ref[i], "T=%g" % T)
                checked += 1
        self.assertGreaterEqual(checked, 5)
        r = run_to_end(self.sumo_cmd(FLAT_NET, self.routes("coarsew"), "coarsew", "2", ["-e", "10"]))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(len([s for s in r.stdout.splitlines() if "approximate" in s and "MOVES" in s]), 1, r.stdout)
        # a 2 s step does not divide a second either, but that is not the message to give (it would suggest a fix)
        self.assertNotIn("divide", r.stdout)

    def test_blocked_parking_egress_is_idle(self):
        # a vehicle that parked from speed and cannot re-enter the road idles in the transfer: executeMove does not
        # run for it, the MSVehicleTransfer hook must bring the state to idle (mode 1) instead of leaving the mode
        # held when it parked. Mode 1 is CO2 = 1 mg/s. This holds for a short parking (5 s) only: after a parking stop
        # over shutOffStopDuration SUMO's engine-off rule still holds the stop during the blocked egress, which then
        # emits nothing (test_engine_off.test_blocked_egress_after_long_parking_is_off).
        import traci
        rou = os.path.join(self.tmp, "park.rou.xml")
        with open(rou, "w") as f:
            f.write('<routes>\n'
                    '  <vType id="t" emissionClass="MOVES/%s" maxSpeed="60" accel="3" decel="3" minGap="2" '
                    'length="4"/>\n'
                    '  <route id="r" edges="e"/>\n'
                    '  <vehicle id="p" type="t" route="r" depart="0" departSpeed="15" departPos="400">\n'
                    '    <stop lane="e_0" endPos="600" duration="5" parking="true"/>\n  </vehicle>\n'
                    '  <vehicle id="b" type="t" route="r" depart="15" departSpeed="0" departPos="598"/>\n'
                    '</routes>\n' % synthetic.GASOLINE)
        cmd = self.sumo_cmd(FLAT_NET, rou, "park", "0.1", ["-e", "40"])
        start_traci(cmd, "park", os.path.join(self.tmp, "park.log"))
        conn = traci.getConnection("park")
        seen = []
        try:
            t = 0.0
            while t < 40 - 1e-9:
                if "b" in conn.vehicle.getIDList():
                    conn.vehicle.setSpeedMode("b", 0)
                    conn.vehicle.setSpeed("b", 0)
                conn.simulationStep()
                t = round(t + 0.1, 6)
                if "p" in conn.vehicle.getIDList():
                    seen.append((t, conn.vehicle.getStopState("p"), conn.vehicle.getCO2Emission("p"),
                                 conn.vehicle.getSpeed("p")))
        finally:
            conn.close()
        # the vehicle is parked (stop state bit 2 = parking) with the blocker in its way from second 15
        blocked = [(t, co2) for t, st, co2, v in seen if t > 20 and st & 2 and v == 0]
        self.assertGreater(len(blocked), 20, "the vehicle never idled blocked in a parking: %r" % seen[-5:])
        # after the first whole second of idling every step reports idle
        for t, co2 in blocked[15:]:
            self.close(co2, 1.0, "t=%g" % t)

    def test_cycle_gap_clears_history(self):
        # more than 1.5 s without a row: the history of the earlier rows must not count (a teleport or a long stop)
        first = [40.0, 38.5, 37.0, 35.5, 34.0]      # mph, steadily braking by 1.5 mph/s
        second = [30.0, 28.5, 27.0, 25.5]           # continues the braking after the gap, from a lower speed
        rows = [(i + 1, mph) for i, mph in enumerate(first)] + [(20 + i, mph) for i, mph in enumerate(second)]
        cycle = os.path.join(self.tmp, "gap.csv")
        with open(cycle, "w") as f:
            for t, mph in rows:
                f.write("%d;%r\n" % (t, mph * MPH))
        out = os.path.join(self.tmp, "gap.out")
        r = run_to_end([DRIVING_CYCLE, "-e", "MOVES/" + synthetic.GASOLINE, "-t", cycle, "-o", out,
                        "--moves-path", self.data, "--compute-a", "-q"])
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(out) as f:
            got = [float(line.split(";")[5]) for line in f]   # t;v;a;slope;CO;CO2
        a = [running_mode(m) for m in assign_modes([m for _, m in rows[:5]], [0.0] * 5, PHYS)]
        b = [running_mode(m) for m in assign_modes([m for _, m in rows[5:]], [0.0] * 4, PHYS)]
        expected = (a + b)[1:]   # --compute-a consumes the first row
        self.assertEqual(len(got), len(expected))
        for g, e in zip(got, expected):
            self.close(g, e)
        # the braking of the first block is mode 0 from its 4th second; with the old history the second block would
        # start braking at once (its first second is 4 mph below the last one), with a cleared one it restarts
        self.assertEqual(a[3], 0)
        self.assertEqual(b[3], 0)
        self.assertNotIn(0, b[:3])

    def test_slow_cycle_keeps_history_and_warns_once(self):
        # a 0.5 Hz cycle (a row every 2 s) never sets the step length, which stays 1 s. The gap rule must follow the
        # rows' own spacing: with the fixed 1.5 s limit every row would clear the history, dv would be 0 and braking
        # could never fire, without a word. The modes are only approximate (rows are not seconds): say so, once.
        rows = [(2 * (i + 1), m) for i, m in enumerate([40.0, 40.0, 40.0, 40.0, 38.5, 37.0, 35.5, 34.0, 32.5, 31.0])]
        cycle = os.path.join(self.tmp, "slow.csv")
        with open(cycle, "w") as f:
            for t, mph in rows:
                f.write("%d;%r\n" % (t, mph * MPH))
        out = os.path.join(self.tmp, "slow.out")
        r = run_to_end([DRIVING_CYCLE, "-e", "MOVES/" + synthetic.GASOLINE, "-t", cycle, "-o", out,
                        "--moves-path", self.data, "--compute-a", "-q"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(r.stdout.count("rows more than 1 s apart"), 1, r.stdout)
        with open(out) as f:
            got = [float(line.split(";")[5]) for line in f]   # t;v;a;slope;CO;CO2
        # the first row only starts the history (it can be told from a teleport only by the next gap), so the rows
        # are judged as a trace that begins with the second one
        ref = [running_mode(m) for m in assign_modes([m for _, m in rows[1:]], [0.0] * (len(rows) - 1), PHYS)]
        self.assertIn(0, ref, "the trace must brake")
        self.assertEqual(len(got), len(rows) - 1)
        for g, e in zip(got, ref):
            self.close(g, e)
        # a cycle at 1 Hz does not get the warning, and its rows are the seconds of the trace
        with open(cycle, "w") as f:
            for t, mph in rows:
                f.write("%d;%r\n" % (t // 2, mph * MPH))
        r = run_to_end([DRIVING_CYCLE, "-e", "MOVES/" + synthetic.GASOLINE, "-t", cycle, "-o", out,
                        "--moves-path", self.data, "--compute-a", "-q"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("1 s apart", r.stdout)
        with open(out) as f:
            got = [float(line.split(";")[5]) for line in f]
        every = [running_mode(m) for m in assign_modes([m for _, m in rows], [0.0] * len(rows), PHYS)][1:]
        self.assertEqual(len(got), len(rows) - 1)
        for g, e in zip(got, every):
            self.close(g, e)
        self.assertIn(0, every)   # the same braking now fires, one row per second

    def test_state_not_shared_between_trajectory_ids(self):
        # two vehicles of one netstate file keep separate histories: a brakes, b cruises
        traj = os.path.join(self.tmp, "traj.xml")
        ms = {"a": [40.0, 38.0, 36.0, 34.0, 32.0, 30.0], "b": [40.0] * 6}   # mph
        with open(traj, "w") as f:
            f.write('<trajectories timeStepSize="1000">\n')
            for t in range(6):
                f.write('  <timestep time="%d">\n' % t)
                for vid in ("a", "b"):
                    f.write('    <vehicle id="%s" speed="%r"/>\n' % (vid, ms[vid][t] * MPH))
                f.write('  </timestep>\n')
            f.write('</trajectories>\n')
        r = run_to_end([DRIVING_CYCLE, "-e", "MOVES/" + synthetic.GASOLINE, "-n", traj,
                        "-o", os.path.join(self.tmp, "traj.out"), "--moves-path", self.data, "--compute-a", "-q"])
        self.assertEqual(r.returncode, 0, r.stdout)
        lines = [ln for ln in r.stdout.splitlines() if re.match(r"^[0-9.e+-]+(;[0-9.e+-]+)+$", ln)]
        # per timestep the rows of a then b, and the first timestep is consumed by --compute-a
        self.assertEqual(len(lines), 10, r.stdout)
        got = {"a": [float(s.split(";")[5]) for s in lines[0::2]], "b": [float(s.split(";")[5]) for s in lines[1::2]]}
        for vid in ("a", "b"):
            want = [running_mode(m) for m in assign_modes(ms[vid], [0.0] * 6, PHYS)][1:]
            for g, e in zip(got[vid], want):
                self.close(g, e, vid)
        # a brakes by 2 mph/s: from its 4th second on that is mode 0 only if it keeps its own history
        self.assertIn(0, got["a"])
        self.assertNotIn(0, got["b"])

    def test_traci_load_uses_the_new_data_dir_and_time_offset(self):
        # traci.load starts another simulation in the same process: the options it brings (the data directory, the time
        # offset) are the ones that count, not those of the first load. A forced 15 m/s cruise is mode 22: 22 mg/s
        # in the hour-0 condition of the data dir, 220 in every other hour; the second directory has every rate x3.
        import traci
        triple = os.path.join(self.tmp, "triple")
        synthetic.write(triple, scale=3.0)
        rou = self.routes("loaded", depart="0", depart_speed="15")

        def args(data, offset):
            cmd = self.sumo_cmd(FLAT_NET, rou, "loaded", "0.1", ["--moves-time-offset", str(offset), "-v"])
            cmd[cmd.index("--moves-path") + 1] = data
            return cmd

        def cruise(conn):
            """the CO2 of the vehicle after a few steps at a forced 15 m/s"""
            seen = None
            for _ in range(30):
                if "v" in conn.vehicle.getIDList():
                    conn.vehicle.setSpeedMode("v", 0)
                    conn.vehicle.setSpeed("v", 15.0)
                conn.simulationStep()
                if "v" in conn.vehicle.getIDList():
                    seen = conn.vehicle.getCO2Emission("v")
            return seen
        start_traci(args(self.data, 0), "load", os.path.join(self.tmp, "load.log"))
        conn = traci.getConnection("load")
        try:
            self.close(cruise(conn), 22.0, "first load")
            conn.load(args(triple, 0)[1:])
            self.close(cruise(conn), 66.0, "another data dir")
            conn.load(args(triple, 7200)[1:])
            self.close(cruise(conn), 660.0, "the same data dir at another time of day: hour 2 is condition 1")
            conn.load(args(self.data, 0)[1:])
            self.close(cruise(conn), 22.0, "back to the first data dir and time offset")
            # a data directory that cannot be read is an error, never a silent reuse of the one that was loaded
            with self.assertRaises((traci.TraCIException, traci.FatalTraCIError)):
                conn.load(args(os.path.join(self.tmp, "nowhere"), 0)[1:])
                conn.simulationStep()
        finally:
            with contextlib.suppress(Exception):
                conn.close()
        with open(os.path.join(self.tmp, "load.log")) as f:
            log = f.read()
        self.assertEqual(log.count("Loaded MOVES data from"), 3, log)   # the two data dirs, then the first one again
        self.assertIn("emissionClass with name 'MOVES/%s' doesn't exist" % synthetic.GASOLINE, log)

    def test_sumo_reports_every_pollutant_of_an_ev_and_a_gasoline_class(self):
        # the tripinfo of bin/sumo against the data dir's rates (CO2 is the mode id in mg/s, the other columns are
        # fixed multiples: CO 2x, HC 3x, NOx 4x, PMx 5x; gasoline fuel 25x as g per g, an EV's energy 22/3.6 Wh/s in
        # mode 22). Both vehicles cruise at a forced 15 m/s, flat: every step is mode 22, hour 0.
        import traci
        rou = os.path.join(self.tmp, "both.rou.xml")
        with open(rou, "w") as f:
            f.write('<routes>\n'
                    '  <vType id="g" emissionClass="MOVES/%s" maxSpeed="60" accel="3" decel="9" length="4"/>\n'
                    '  <vType id="e" emissionClass="MOVES/%s" maxSpeed="60" accel="3" decel="9" length="4"/>\n'
                    '  <route id="r" edges="e"/>\n'
                    '  <vehicle id="g" type="g" route="r" depart="0" departSpeed="15" departPos="2900"/>\n'
                    '  <vehicle id="e" type="e" route="r" depart="0" departSpeed="15" departPos="2800"/>\n'
                    '</routes>\n' % (synthetic.GASOLINE, synthetic.ELECTRIC))
        cmd = self.sumo_cmd(FLAT_NET, rou, "both", "0.1")
        start_traci(cmd, "both", os.path.join(self.tmp, "both.log"))
        conn = traci.getConnection("both")
        try:
            for _ in range(400):
                for vid in conn.vehicle.getIDList():
                    conn.vehicle.setSpeedMode(vid, 0)
                    conn.vehicle.setSpeed(vid, 15.0)
                conn.simulationStep()
                if not conn.vehicle.getIDList():
                    break
        finally:
            conn.close()
        trips = {t.get("id"): t for t in ET.parse(self.tripinfo).getroot().iter("tripinfo")}
        self.assertEqual(sorted(trips), ["e", "g"])
        em = {i: {k: float(v) for k, v in t.find("emissions").attrib.items()} for i, t in trips.items()}
        duration = {i: float(t.get("duration")) for i, t in trips.items()}
        g, e = em["g"], em["e"]
        # the absolute scale: 22 mg/s over the time the vehicle was on the road (within one step)
        self.assertAlmostEqual(g["CO2_abs"], 22.0 * duration["g"], delta=22.0 * 0.15)
        for key, factor in (("CO_abs", 2), ("HC_abs", 3), ("NOx_abs", 4), ("PMx_abs", 5)):
            self.assertAlmostEqual(g[key], factor * g["CO2_abs"], delta=1e-6 * g["CO2_abs"], msg=key)
            self.assertAlmostEqual(e[key], factor * e["NOx_abs"] / 4, delta=1e-6 * e["NOx_abs"], msg=key)
        # fuel: 90 g/h per mode id against CO2's 3.6 g/h, so 25 times the CO2 mass
        self.assertAlmostEqual(g["fuel_abs"], 25.0 * g["CO2_abs"], delta=1e-6 * g["fuel_abs"])
        self.assertEqual(g["electricity_abs"], 0.0)
        # the EV: no tailpipe CO2 or fuel, electricity 22 kJ/s = 22/3.6 Wh/s, and NOx (invented) 88 mg/s
        self.assertEqual((e["CO2_abs"], e["fuel_abs"]), (0.0, 0.0))
        self.assertAlmostEqual(e["NOx_abs"], 88.0 * duration["e"], delta=88.0 * 0.15)
        self.assertAlmostEqual(e["electricity_abs"], 22.0 / 3.6 * duration["e"], delta=22.0 / 3.6 * 0.15)
        self.assertAlmostEqual(e["electricity_abs"] / e["NOx_abs"], (22.0 / 3.6) / 88.0, places=6)

    def test_amitran_output_vehicle_class_and_fuel_follow_the_fleet_mapping(self):
        # --amitran-output is where getAmitranVehicleClass and getFuel are read: the vehicle class must be the one
        # fleet.py gives the source type (41, 42 bus; 43 coach), spelled as Amitran does
        amitran = {"motorcycle": "Motorcycle", "passenger": "Passenger", "delivery": "Delivery", "bus": "UrbanBus",
                   "coach": "Coach", "truck": "Truck", "trailer": "Trailer"}
        fuels = {1: "Gasoline", 2: "Diesel", 3: "CNG", 5: "Gasoline", 9: "Electricity"}
        classes = []
        for st, vclass in sorted(fleet.VCLASS.items()):
            reg = {"motorcycle": 10, "passenger": 20, "delivery": 30}.get(vclass, 40 + st % 10)
            classes.append("%d_%d_%d_1_2018" % (st, reg, 1 if st < 40 else 2))
        classes += ["21_20_2_1_2018", "21_20_3_1_2018", "21_20_5_1_2018", "21_20_9_30_2018"]
        data = os.path.join(self.tmp, "all_types")
        synthetic.write(data, classes=classes)
        rou = os.path.join(self.tmp, "types.rou.xml")
        with open(rou, "w") as f:
            f.write('<routes>\n  <route id="r" edges="e"/>\n')
            for i, c in enumerate(classes):
                f.write('  <vType id="t%s" emissionClass="MOVES/%s" length="4"/>\n' % (c, c))
            for i, c in enumerate(classes):
                f.write('  <vehicle id="v%d" type="t%s" route="r" depart="%d" departSpeed="10"/>\n' % (i, c, i))
            f.write('</routes>\n')
        out = os.path.join(self.tmp, "amitran.xml")
        r = run_to_end([SUMO, "-n", FLAT_NET, "-r", rou, "--moves-path", data, "--amitran-output", out, "-e", "40",
                        "--no-step-log", "--seed", "1"])
        self.assertEqual(r.returncode, 0, r.stdout)
        configs = {c.get("ref"): c for c in ET.parse(out).getroot().iter("actorConfig")}
        self.assertEqual(sorted(configs), sorted("t" + c for c in classes))
        for c in classes:
            st, _, fuel = [int(x) for x in c.split("_")[:3]]
            self.assertEqual(configs["t" + c].get("vehicleClass"), amitran[fleet.VCLASS[st]], c)
            self.assertEqual(configs["t" + c].get("fuel"), fuels[fuel], c)
        self.assertEqual({configs["t%s" % c].get("vehicleClass") for c in classes if c.startswith(("41_", "42_"))},
                         {"UrbanBus"})
        self.assertEqual(configs["t43_43_2_1_2018"].get("vehicleClass"), "Coach")

    def test_trajectory_time_going_back_resets_that_vehicles_history_and_warns_once(self):
        # a row whose time goes backwards (or repeats) for an id is not the next second of that vehicle: the speeds
        # before it must not count as its history. Vehicle a brakes by 1.5 mph/s in three stretches, the second starts
        # after a jump back in time, the third repeats a time. The three-second braking rule (mode 0) needs three new
        # seconds after each reset, as it does at the start; the vehicle b without a jump keeps its history.
        def brake(start):
            return [start - 1.5 * i for i in range(6)]
        stretches = [(0, brake(40.0)), (3, brake(36.0)), (8, brake(32.0))]   # first time of each; the 2nd goes back
        rows = [(t0 + i, mph) for t0, speeds in stretches for i, mph in enumerate(speeds)]
        self.assertEqual([t for t, _ in rows][5:7], [5, 3])                  # the jump back
        self.assertEqual([t for t, _ in rows][11:13], [8, 8])                # the repeat: stretch 2 ended at 8
        traj = os.path.join(self.tmp, "back.xml")
        with open(traj, "w") as f:
            f.write('<trajectories timeStepSize="1000">\n')
            for t, mph in rows:
                f.write('  <timestep time="%d">\n    <vehicle id="a" speed="%r"/>\n  </timestep>\n' % (t, mph * MPH))
            f.write('</trajectories>\n')
        r = run_to_end([DRIVING_CYCLE, "-e", "MOVES/" + synthetic.GASOLINE, "-n", traj,
                        "-o", os.path.join(self.tmp, "back.out"), "--moves-path", self.data, "--compute-a", "-q"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(len([ln for ln in r.stdout.splitlines() if "goes from" in ln]), 1, r.stdout)
        self.assertIn("'a'", r.stdout)
        got = [float(ln.split(";")[5]) for ln in r.stdout.splitlines() if re.match(r"^[0-9.e+-]+(;[0-9.e+-]+)+$", ln)]
        expected = []
        for _, speeds in stretches:   # each stretch starts a history: its first row is consumed by --compute-a
            expected += [running_mode(m) for m in assign_modes(speeds, [0.0] * len(speeds), PHYS)][1:]
        self.assertEqual(len(got), len(expected), r.stdout)
        for g, e in zip(got, expected):
            self.close(g, e)
        # each stretch brakes into mode 0 only from its own fourth second; without the reset the second and third
        # would be in mode 0 at once, since the seconds before them were braking too
        for k in range(3):
            own = got[5 * k:5 * k + 5]
            self.assertNotIn(0, own[:2], "stretch %d: braking carried over from the one before" % k)
            self.assertEqual(own[2], 0, "stretch %d: its own third braking second" % k)
        # a model without a per-vehicle state keeps emissionsDrivingCycle's behavior from before MOVES: no warning
        # and no reset (only the very first row is consumed by --compute-a), so its outputs do not change
        r = run_to_end([DRIVING_CYCLE, "-e", "HBEFA4/PC_petrol_Euro-4", "-n", traj,
                        "-o", os.path.join(self.tmp, "back_hbefa.out"), "--compute-a", "-q"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("goes from", r.stdout)
        got = [ln for ln in r.stdout.splitlines() if re.match(r"^[0-9.e+-]+(;[0-9.e+-]+)+$", ln)]
        self.assertEqual(len(got), len(rows) - 1, r.stdout)

    def test_hourly_conditions_micro_run_gives_no_stateless_warning(self):
        # The hour-0 warning is for consumers without a vehicle state (routing, emissionsMap, meso), which fall back
        # to the condition of hour 0. Every micro vehicle has a state from its insertion step on, so an ordinary run
        # with hourly conditions and every consumer (device, emission-output, edge mean-data) must not give it; a
        # warning there would tell the user that the rates are of the wrong hour when they are not.
        warning = "Stateless MOVES emissions"
        rou = os.path.join(self.tmp, "nowarn.rou.xml")
        with open(rou, "w") as f:
            f.write('<routes>\n  <vType id="t" emissionClass="MOVES/%s" accel="3"/>\n  <route id="r" edges="e"/>\n'
                    % synthetic.GASOLINE)
            for i, depart in enumerate(("0", "2.5", "5", "7.3")):   # whole and mid-second insertions
                f.write('  <vehicle id="v%d" type="t" route="r" depart="%s" departSpeed="0"/>\n' % (i, depart))
            f.write('</routes>\n')
        add = os.path.join(self.tmp, "nowarn.add.xml")
        with open(add, "w") as f:
            f.write('<additional>\n  <edgeData id="ed" type="emissions" period="10" file="%s"/>\n</additional>\n'
                    % os.path.join(self.tmp, "nowarn.edgedata.xml"))
        r = run_to_end(self.sumo_cmd(FLAT_NET, rou, "nowarn", "0.1", ["-a", add, "-e", "60"]))
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(self.emission_out) as f:
            self.assertGreater(len(re.findall(r'<vehicle id="v3"', f.read())), 10,
                               "every vehicle must have been inserted and written")
        self.assertNotIn(warning, r.stdout)
        # the control: a router has no vehicle state, so with the same hourly conditions it does warn
        trips = os.path.join(self.tmp, "nowarn.trips.xml")
        with open(trips, "w") as f:
            f.write('<routes>\n  <vType id="t" emissionClass="MOVES/%s"/>\n'
                    '  <trip id="a" type="t" depart="0" from="in" to="out"/>\n</routes>\n' % synthetic.GASOLINE)
        r = run_to_end([DUAROUTER, "-n", TWO_NET, "-r", trips, "-o", os.path.join(self.tmp, "nowarn.routed.xml"),
                        "--moves-path", self.data, "--weight-attribute", "CO2"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(warning, r.stdout)

    def test_insertion_state_has_the_hour_and_the_insertion_second_is_sampled(self):
        # Insertion comes after the movements, so the insertion step has no updateState; the state the vehicle gets
        # there (initState) must give its emission-output row the condition of the hour of insertion, not the
        # stateless hour-0 one: hour 1 is condition 1, x10. The vehicle's state at the whole second it is inserted
        # in (its departure speed 0) is that second's sample, taken by the first updateState: the rows (3600, 3601]
        # idle, and the second 3601 has that sample before it, so it is an acceleration mode, as opmode.py gives for
        # the vehicle's 1 Hz fcd starting at 3600. Without that sample second 3601 would have dv = 0.
        cmd = self.sumo_cmd(FLAT_NET, self.routes("ins", depart="3600", depart_speed="0"), "ins", "0.1",
                            ["-b", "3600", "-e", "3610"])
        r = run_to_end(cmd)
        self.assertEqual(r.returncode, 0, r.stdout)
        rows = [(float(ts.get("time")), float(v.get("speed")), float(v.get("CO2")))
                for ts in ET.parse(self.emission_out).getroot().iter("timestep") for v in ts.iter("vehicle")]
        self.assertEqual(rows[0][0], 3600.0)
        idle = running_mode(assign_modes([0.0], [0.0], PHYS)[0])
        self.close(rows[0][2], 10.0 * idle, "insertion row: the mode of the departure speed in hour 1")
        by_time = {round(t, 1): (speed, co2) for t, speed, co2 in rows}
        for k in range(1, 11):
            T = round(3600.0 + 0.1 * k, 1)
            self.close(by_time[T][1], 10.0 * idle, "T=%g: second 3600, the departure speed" % T)
        v = by_time[3601.0][0] / MPH
        self.assertGreater(v, 1.0, "the vehicle must accelerate in its insertion second")
        unsampled = running_mode(assign_modes([v], [0.0], PHYS)[0])
        sampled = running_mode(assign_modes([0.0, v], [0.0, 0.0], PHYS)[1])
        self.assertNotEqual(unsampled, sampled, "the test must tell a skipped insertion second apart")
        for k in range(1, 11):
            T = round(3601.0 + 0.1 * k, 1)
            self.close(by_time[T][1], 10.0 * sampled, "T=%g: second 3601 has the insertion second before it" % T)


if __name__ == '__main__':
    unittest.main()
