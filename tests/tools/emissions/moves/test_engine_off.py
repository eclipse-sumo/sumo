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

# @file    test_engine_off.py
# @author  Justin Stewart
# @date    2026-12-02

"""
The MOVES model honors SUMO's engine shut-off rule (EnergyParams::isEngineOff, as HBEFA4 does): a stop planned
for longer than shutOffStopDuration (default 300 s, strictly more) switches the engine off, and an engine that
is off emits nothing. Without the rule a vehicle parked for hours would idle the whole time, and phase 2 books a
start for the restart, which would then be counted on top of that idle. bin/sumo runs a vehicle on the flat net
with the fictional data directory of synthetic.py, where idle (mode 1) in hour 0 is CO2 1, CO 2, HC 3, NOx 4,
PMx 5 and fuel 25 mg/s. Skipped when the binaries are not built.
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
from test_stateful import FLAT_NET, SUMO, need_binaries, run_to_end, start_traci  # noqa: E402

POLLUTANTS = ("CO2", "CO", "HC", "NOx", "PMx", "fuel", "electricity")
# the idle rates of the gasoline class in condition 0 (hour 0), mg/s; electricity is 0 for a gasoline class
IDLE = {"CO2": 1.0, "CO": 2.0, "HC": 3.0, "NOx": 4.0, "PMx": 5.0, "fuel": 25.0, "electricity": 0.0}
TS = 0.1


class TestEngineOff(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        need_binaries()
        cls.tmp = tempfile.mkdtemp(prefix="moves_engine_off_")
        cls.data = os.path.join(cls.tmp, "data")
        synthetic.write(cls.data)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def routes(self, name, duration, parking=False, type_params=""):
        """A gasoline vehicle 'v' stops at 200 m for duration seconds, an electric one 'ev' at 1100 m (so that the
        electricity column is not 0 by class alone). The approach is gentle (decel 0.3): the mode held when the
        vehicle stands is idle, not braking (mode 0 has no emissions in synthetic.py and would hide an idle)."""
        path = os.path.join(self.tmp, name + ".rou.xml")
        stop = 'duration="%s"%s' % (duration, ' parking="true"' if parking else '')
        with open(path, "w") as f:
            f.write('<routes>\n'
                    '  <vType id="t" emissionClass="MOVES/%s" maxSpeed="60" accel="3" decel="0.3" minGap="2" '
                    'length="4">%s</vType>\n'
                    '  <vType id="e" emissionClass="MOVES/%s" maxSpeed="60" accel="3" decel="0.3" minGap="2" '
                    'length="4">%s</vType>\n'
                    '  <route id="r" edges="e"/>\n'
                    '  <vehicle id="v" type="t" route="r" depart="0" departSpeed="0" departPos="190">\n'
                    '    <stop lane="e_0" endPos="200" %s/>\n  </vehicle>\n'
                    '  <vehicle id="ev" type="e" route="r" depart="0" departSpeed="0" departPos="1090">\n'
                    '    <stop lane="e_0" endPos="1100" %s/>\n  </vehicle>\n'
                    '</routes>\n' % (synthetic.GASOLINE, type_params, synthetic.ELECTRIC, type_params, stop, stop))
        return path

    def cmd(self, name, rou, end):
        self.emission_out = os.path.join(self.tmp, name + ".emission.xml")
        self.tripinfo = os.path.join(self.tmp, name + ".tripinfo.xml")
        self.stops = os.path.join(self.tmp, name + ".stops.xml")
        return [SUMO, "-n", FLAT_NET, "-r", rou, "--moves-path", self.data, "--step-length", str(TS),
                "--emission-output", self.emission_out, "--emission-output.precision", "6",
                "--tripinfo-output", self.tripinfo, "--stop-output", self.stops,
                "--device.emissions.probability", "1", "--no-step-log", "--seed", "1", "-e", str(end)]

    def run_sumo(self, name, rou, end):
        r = run_to_end(self.cmd(name, rou, end))
        self.assertEqual(r.returncode, 0, r.stdout)

    def rows(self, veh):
        """[(time, {attr: value})] of the emission-output rows of veh"""
        out = []
        for ts in ET.parse(self.emission_out).getroot().iter("timestep"):
            for v in ts.iter("vehicle"):
                if v.get("id") == veh:
                    out.append((float(ts.get("time")), {p: float(v.get(p)) for p in POLLUTANTS}))
        return out

    def stop_period(self, veh):
        info = [s for s in ET.parse(self.stops).getroot().iter("stopinfo") if s.get("id") == veh]
        self.assertEqual(len(info), 1)
        return float(info[0].get("started")), float(info[0].get("ended"))

    def stop_rows(self, veh, settle=2.0):
        """the rows of the stop, without the first settle seconds (the mode of the approach is held until the next
        whole second) and the last step (the departure from the stop)"""
        started, ended = self.stop_period(veh)
        rows = [(t, e) for t, e in self.rows(veh) if started + settle <= t < ended - TS / 2]
        self.assertGreater(len(rows), (ended - started - settle - 1) / TS, "rows missing during the stop of %s" % veh)
        return rows

    def assert_all_zero(self, rows, what):
        for t, e in rows:
            for p in POLLUTANTS:
                self.assertEqual(e[p], 0.0, "%s: %s at t=%g is %g, the engine is off" % (what, p, t, e[p]))

    def assert_idle(self, rows, what):
        for t, e in rows:
            for p in POLLUTANTS:
                self.assertAlmostEqual(e[p], IDLE[p], delta=1e-6, msg="%s: %s at t=%g, the engine idles" % (what, p, t))

    def test_long_stop_engine_off_emits_nothing(self):
        # 400 s is planned over the 300 s default: SUMO switches the engine off, every pollutant (and the EV's
        # electricity) is 0 for the whole stop
        self.run_sumo("long", self.routes("long", 400), 500)
        self.assert_all_zero(self.stop_rows("v"), "gasoline")
        ev = self.stop_rows("ev")
        self.assert_all_zero(ev, "electric")
        # the EV does use electricity when it is not stopped, so its zero above is the engine-off rule
        self.assertGreater(max(e["electricity"] for t, e in self.rows("ev")), 0.0)

    def test_stop_at_threshold_idles(self):
        # the rule is strict: a stop of exactly shutOffStopDuration keeps the engine running (idle rates), one
        # second more switches it off; an off-by-one here books (Task 6) or drops a start for every such stop
        self.run_sumo("at300", self.routes("at300", 300), 400)
        self.assert_idle(self.stop_rows("v"), "300 s")
        self.run_sumo("at301", self.routes("at301", 301), 400)
        self.assert_all_zero(self.stop_rows("v"), "301 s")

    def test_shut_off_stop_duration_param_respected(self):
        # the vType's shutOffStopDuration replaces the 300 s default: a 400 s stop under a 1000 s limit idles
        self.run_sumo("param", self.routes("param", 400, type_params='<param key="shutOffStopDuration" '
                                           'value="1000"/>'), 500)
        self.assert_idle(self.stop_rows("v"), "shutOffStopDuration 1000")

    def test_parking_engine_off(self):
        # Ruling R-P2: a vehicle parked off the road for 400 s emits nothing for every step it is parked (TraCI
        # asks each step), the emission-output has no non-zero row while it is parked, and its device total is the
        # sum of its rows while not parked. SUMO itself already gives 0 while the vehicle is off the road; the
        # model's part is the step it is back on the road with its parking stop still reported (and latched as
        # the engine-off stop), which idled before the rule.
        import traci
        rou = self.routes("park", 400, parking=True)
        start_traci(self.cmd("park", rou, 700) + ["--tripinfo-output.write-unfinished"], "park",
                    os.path.join(self.tmp, "park.log"))
        conn = traci.getConnection("park")
        parked = []
        try:
            t = 0.0
            while conn.simulation.getMinExpectedNumber() > 0:
                conn.simulationStep()
                t = round(t + TS, 6)
                if "v" in conn.vehicle.getIDList() and conn.vehicle.getStopState("v") & 2:
                    parked.append((t, [conn.vehicle.getCO2Emission("v"), conn.vehicle.getCOEmission("v"),
                                       conn.vehicle.getHCEmission("v"), conn.vehicle.getNOxEmission("v"),
                                       conn.vehicle.getPMxEmission("v"), conn.vehicle.getFuelConsumption("v"),
                                       conn.vehicle.getElectricityConsumption("v")]))
        finally:
            conn.close()
        self.assertGreater(len(parked), 3900, "the vehicle never parked")
        for t, e in parked:
            self.assertEqual(e, [0.0] * 7, "t=%g: parked with the engine off" % t)
        started, ended = self.stop_period("v")
        rows = self.rows("v")
        # off the road SUMO writes no row; the one row inside the stop is the re-entry step (back on the road, the
        # parking still latched), the step that idled before the rule: it must be there and be 0
        parked_rows = [(t, e) for t, e in rows if started < t < ended]
        self.assertGreater(len(parked_rows), 0, "no row of the re-entry step inside the stop")
        self.assert_all_zero(parked_rows, "parked rows")
        # the device does not count the insertion step (no executeMove), and the arrival step has no row; the
        # vehicle cruises at the lane speed before it arrives, so the arrival step equals the last row
        trip = [ti for ti in ET.parse(self.tripinfo).getroot().iter("tripinfo") if ti.get("id") == "v"]
        device = float(trip[0].find("emissions").get("CO2_abs"))
        driving = [e["CO2"] for t, e in rows[1:] if not started < t < ended]
        self.assertAlmostEqual(device, (sum(driving) + driving[-1]) * TS, delta=1e-3 * device)

    def test_blocked_egress_after_long_parking_is_off(self):
        # Ruling R4: SUMO latches the stop until the vehicle's next executeMove, which a vehicle blocked from leaving
        # its parking does not get, so after a 400 s parking the blocked egress still counts as engine off and emits
        # nothing (after a short parking it idles, test_stateful.test_blocked_parking_egress_is_idle). A change of
        # the latch in SUMO shows up here.
        import traci
        rou = os.path.join(self.tmp, "blocked.rou.xml")
        with open(rou, "w") as f:
            f.write('<routes>\n'
                    '  <vType id="t" emissionClass="MOVES/%s" maxSpeed="60" accel="3" decel="3" minGap="2" '
                    'length="4"/>\n'
                    '  <route id="r" edges="e"/>\n'
                    '  <vehicle id="p" type="t" route="r" depart="0" departSpeed="15" departPos="400">\n'
                    '    <stop lane="e_0" endPos="600" duration="400" parking="true"/>\n  </vehicle>\n'
                    '  <vehicle id="b" type="t" route="r" depart="405" departSpeed="0" departPos="598"/>\n'
                    '</routes>\n' % synthetic.GASOLINE)
        start_traci(self.cmd("blocked", rou, 440), "blocked", os.path.join(self.tmp, "blocked.log"))
        conn = traci.getConnection("blocked")
        seen = []
        try:
            t = 0.0
            while t < 440 - 1e-9:
                if "b" in conn.vehicle.getIDList():
                    conn.vehicle.setSpeedMode("b", 0)
                    conn.vehicle.setSpeed("b", 0)
                conn.simulationStep()
                t = round(t + TS, 6)
                if "p" in conn.vehicle.getIDList():
                    seen.append((t, conn.vehicle.getStopState("p"), conn.vehicle.getCO2Emission("p")))
        finally:
            conn.close()
        parked_at = min(t for t, st, co2 in seen if st & 2)
        # past the planned end of the parking the vehicle still holds its stop: it waits to leave (blocked); off the
        # road SUMO gives 0 anyway, a blocked egress is where the model is asked (it idled before the rule)
        egress = [(t, co2) for t, st, co2 in seen if st & 2 and t > parked_at + 400 + 1]
        self.assertGreater(len(egress), 100, "the vehicle never waited to leave its parking: %r" % seen[-3:])
        for t, co2 in egress:
            self.assertEqual(co2, 0.0, "t=%g: blocked egress after a 400 s parking" % t)


if __name__ == '__main__':
    unittest.main()
