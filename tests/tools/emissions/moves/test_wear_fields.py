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

# @file    test_wear_fields.py
# @author  Justin Stewart
# @date    2026-12-04

"""
The per-vehicle PM components of MOVES (phase 3 spec 4.2 and 9): with a data directory that has the wear tables, the
emissions device of a MOVES vehicle sums the exhaust (running + start), brake and tire PM of every step and writes them
as PMx_exhaust_abs, PMx_brake_abs, PMx_tire_abs in its tripinfo <emissions> element; TraCI reads the running totals as
device.emissions.PMx_exhaust / PMx_brake / PMx_tire. They are the components whatever --moves-pm says, so the PM a
study attributes to brakes and tires is there without a second run, and with --moves-pm total they add up to PMx.
Without the wear tables (a phase 1/2 directory) and for any other model the output is the one before phase 3. The
fictional data directory is the one of synthetic.py (see test_wear_sim.py). Skipped when the binaries are not built.
"""
import contextlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import synthetic  # noqa: E402
from test_stateful import FLAT_NET, REPO, SUMO, need_binaries, run_to_end, start_traci  # noqa: E402
from test_starts import params, pin_body, pin_cmd  # noqa: E402
from test_wear_sim import close, vtype  # noqa: E402

TS = 0.1
PARTS = ("exhaust", "brake", "tire")
FIELDS = tuple("PMx_%s_abs" % p for p in PARTS)
XSD = os.path.join(REPO, "data", "xsd", "tripinfo_file.xsd")
TRIPINFO_PIN = os.path.join(HERE, "data", "no_wear.tripinfo.xml")
HBEFA = "HBEFA4/PC_petrol_Euro-6ab"


def drive_body(cls=synthetic.GASOLINE, vparams=params(start="true", soak="800")):
    """'v' departs standing (with a start), accelerates, brakes hard into a 20 s lane stop (engine on) and drives off:
    every kind of second, so each component is non-zero"""
    return (vtype(cls=cls, decel=6) + '  <route id="r" edges="e"/>\n'
            '  <vehicle id="v" type="t" route="r" depart="0.3" departSpeed="0" departPos="10">%s\n'
            '    <stop lane="e_0" endPos="400" duration="20"/>\n  </vehicle>\n' % vparams)


def hbefa_body():
    """the MOVES vehicle 'v' of drive_body and an HBEFA4 vehicle 'h' on the same road"""
    return (drive_body() + '  <vType id="h" emissionClass="%s" maxSpeed="15" sigma="0"/>\n'
            '  <vehicle id="h" type="h" route="r" depart="1" departSpeed="0" departPos="800"/>\n' % HBEFA)


class TestWearFields(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        need_binaries()
        cls.tmp = tempfile.mkdtemp(prefix="moves_fields_")
        cls.data = os.path.join(cls.tmp, "data")
        synthetic.write(cls.data)
        # a phase 2 directory: start tables, no wear tables
        cls.old = os.path.join(cls.tmp, "old")
        synthetic.write(cls.old, wear=False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- helpers -------------------------------------------------------------------------------------------

    def cmd(self, name, body, end, pm=None, data=None, extra=()):
        prefix = os.path.join(self.tmp, name)
        with open(prefix + ".rou.xml", "w") as f:
            f.write('<routes>\n%s</routes>\n' % body)
        return prefix, [SUMO, "-n", FLAT_NET, "-r", prefix + ".rou.xml", "--moves-path", data or self.data,
                        "--step-length", str(TS), "--emission-output", prefix + ".emission.xml",
                        "--emission-output.precision", "6", "--precision", "6",
                        "--tripinfo-output", prefix + ".tripinfo.xml", "--tripinfo-output.write-unfinished",
                        "--device.emissions.probability", "1", "--no-step-log", "--seed", "1", "-e", str(end)] + (
                            ["--moves-pm", pm] if pm else []) + list(extra)

    def sumo(self, name, body, end=60, pm=None, data=None, extra=()):
        """run bin/sumo; {vehicle id: the attributes of its tripinfo <emissions>} and the tripinfo path"""
        prefix, cmd = self.cmd(name, body, end, pm, data, extra)
        r = run_to_end(cmd)
        self.assertEqual(r.returncode, 0, r.stdout)
        path = prefix + ".tripinfo.xml"
        return {ti.get("id"): dict(ti.find("emissions").attrib)
                for ti in ET.parse(path).getroot().iter("tripinfo")}, path

    def assert_sum_is_pmx(self, em, what):
        parts = sum(float(em[f]) for f in FIELDS)
        self.assertTrue(close(float(em["PMx_abs"]), parts), "%s: PMx %s, components %r" % (what, em["PMx_abs"], parts))

    # ---- tripinfo ------------------------------------------------------------------------------------------

    def test_tripinfo_has_components_summing_to_pmx_total(self):
        # with --moves-pm total the components are a split of PMx: exhaust + brake + tire = PMx (output precision
        # and a relative 1e-9), each of them non-zero, written after the existing attributes; the same in the
        # mesoscopic model, whose device sums them through its own path
        trips = {}
        for name, extra in (("micro", ()), ("meso", ("--mesosim",))):
            em = trips[name] = self.sumo("sum_" + name, drive_body(), pm="total", extra=extra)[0]["v"]
            self.assert_sum_is_pmx(em, name)
            for f in FIELDS:
                self.assertGreater(float(em[f]), 1000.0, "%s: %s" % (name, f))
            self.assertEqual(list(em)[-3:], list(FIELDS), name)
        # the components are the PMx of the single-process runs: exhaust includes the start (micro: mesoscopic
        # vehicles have no operating-mode state and book no start)
        exhaust, _ = self.sumo("sum_exhaust", drive_body(), pm="exhaust")
        nostart, _ = self.sumo("sum_nostart", drive_body(vparams=""), pm="exhaust")
        self.assertEqual(trips["micro"]["PMx_exhaust_abs"], exhaust["v"]["PMx_abs"])
        self.assertGreater(float(exhaust["v"]["PMx_abs"]) - float(nostart["v"]["PMx_abs"]), 5 * 108000.0 - 1e-3,
                           "the start's exhaust PM")

    def test_components_independent_of_moves_pm(self):
        # spec 9: the fields are always the components; --moves-pm only chooses what PMx is
        runs = {pm: self.sumo("indep_" + pm, drive_body(), pm=pm)[0]["v"]
                for pm in ("exhaust", "brake", "tire", "total")}
        default = self.sumo("indep_default", drive_body())[0]["v"]
        for pm, em in runs.items():
            for f in FIELDS:
                self.assertEqual(em[f], default[f], "%s with --moves-pm %s" % (f, pm))
        for p in PARTS:
            self.assertEqual(runs[p]["PMx_abs"], runs[p]["PMx_%s_abs" % p], "--moves-pm %s" % p)
        self.assert_sum_is_pmx(runs["total"], "total")

    def test_ev_has_wear_but_no_exhaust(self):
        # Review Focus 3: an EV has no exhaust PM (its running and start PM are 0, as in MOVES) but brake and tire
        # wear like any vehicle: the fields are there, exhaust 0, and PMx with total is brake + tire
        ev = os.path.join(self.tmp, "ev")
        synthetic.write(ev)
        for table, column in (("running.csv", "pm25_gh"), ("starts.csv", "pm25_g")):
            path = os.path.join(ev, table)
            with open(path) as f:
                lines = f.read().splitlines()
            col = lines[0].split(",").index(column)
            for i, line in enumerate(lines[1:], 1):
                cells = line.split(",")
                if cells[0] == synthetic.ELECTRIC:
                    cells[col] = "0.0"
                    lines[i] = ",".join(cells)
            with open(path, "w") as f:
                f.write("\n".join(lines) + "\n")
        em = self.sumo("ev", drive_body(cls=synthetic.ELECTRIC), pm="total", data=ev)[0]["v"]
        self.assertEqual(float(em["PMx_exhaust_abs"]), 0.0)
        self.assertGreater(float(em["PMx_brake_abs"]), 1000.0)
        self.assertGreater(float(em["PMx_tire_abs"]), 1000.0)
        self.assertTrue(close(float(em["PMx_abs"]), float(em["PMx_brake_abs"]) + float(em["PMx_tire_abs"])))
        self.assertGreater(float(em["electricity_abs"]), 0.0, "the EV drives on electricity")

    def test_non_moves_vehicle_unaffected(self):
        # Review Focus 5: an HBEFA4 vehicle next to a MOVES one, with --moves-pm total: no error, no component
        # fields, the same emissions as in a run without the MOVES options; the MOVES vehicle has its fields
        trip, _ = self.sumo("hbefa_total", hbefa_body(), pm="total")
        plain, _ = self.sumo("hbefa_plain", hbefa_body())
        self.assertEqual(trip["h"], plain["h"])
        for f in FIELDS:
            self.assertNotIn(f, trip["h"])
            self.assertIn(f, trip["v"])
        self.assertGreater(float(trip["h"]["CO2_abs"]), 0.0)

    def test_no_fields_without_wear_tables(self):
        # a phase 2 data directory (no wear tables) gives the phase 2 tripinfo byte for byte
        # (data/no_wear.tripinfo.xml, from the root element on; regenerated with the binary of 48ad43e78, the
        # sampling-instant fix, and checked against opmode.py for vehicle g) and the phase 2 emission-output;
        # a directory with the wear tables adds only the three fields
        def run(name, data):
            rou = os.path.join(self.tmp, name + ".rou.xml")
            with open(rou, "w") as f:
                f.write('<routes>\n%s</routes>\n' % pin_body())
            trip = os.path.join(self.tmp, name + ".tripinfo.xml")
            r = run_to_end(pin_cmd(rou, data, os.path.join(self.tmp, name + ".emission.xml")) +
                           ["--tripinfo-output", trip, "--tripinfo-output.write-unfinished"])
            self.assertEqual(r.returncode, 0, r.stdout)
            with open(trip) as f:
                got = f.read()
            return got[got.index("<tripinfos"):]
        with open(TRIPINFO_PIN) as f:
            want = f.read()
        self.assertEqual(run("pin_old", self.old), want)
        new = run("pin_new", self.data)
        self.assertEqual(new.count("PMx_brake_abs="), 3, "every MOVES vehicle has the fields")
        self.assertEqual(re.sub(r' PMx_(exhaust|brake|tire)_abs="[^"]*"', "", new), want)

    def test_tripinfo_validates_against_xsd(self):
        # the new attributes are in the schema: a tripinfo with MOVES (fields) and HBEFA4 (none) vehicles validates
        # against data/xsd/tripinfo_file.xsd with xmllint
        xmllint = shutil.which("xmllint")
        if xmllint is None:
            self.skipTest("xmllint is not installed")
        _, path = self.sumo("xsd", hbefa_body(), pm="total", extra=["--xml-validation.net", "never"])
        r = subprocess.run([xmllint, "--noout", "--nonet", "--schema", XSD, path], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(path) as f:
            self.assertIn("PMx_tire_abs=", f.read())

    # ---- TraCI ---------------------------------------------------------------------------------------------

    def test_traci_device_parameters_running_totals(self):
        # device.emissions.PMx_exhaust / _brake / _tire are the running totals (mg) of the device: never
        # decreasing, after every step their sum is PMx of the emission-output rows of the steps so far (--moves-pm
        # total; the insertion row is not counted by the device), and at the end they are the tripinfo values.
        # Unknown keys and the keys on a non-MOVES vehicle are SUMO's usual unknown-key error.
        import traci
        prefix, cmd = self.cmd("traci", hbefa_body(), 60, pm="total")
        start_traci(cmd, "fields", prefix + ".log")
        conn = traci.getConnection("fields")
        seen = []
        try:
            while conn.simulation.getTime() < 60 - TS / 2:
                conn.simulationStep()
                if "v" in conn.vehicle.getIDList():
                    seen.append((round(conn.simulation.getTime(), 1),
                                 [float(conn.vehicle.getParameter("v", "device.emissions.PMx_" + p)) for p in PARTS]))
            for veh, key in (("v", "PMx_wheel"), ("h", "PMx_brake"), ("h", "PMx_exhaust")):
                with self.assertRaises(traci.TraCIException) as cm:
                    conn.vehicle.getParameter(veh, "device.emissions." + key)
                self.assertIn("is not supported for device of type 'emissions'", str(cm.exception), key)
        finally:
            with contextlib.suppress(Exception):
                conn.close()
        self.assertGreater(len(seen), 500)
        rows = []
        for ts in ET.parse(prefix + ".emission.xml").getroot().iter("timestep"):
            for v in ts.iter("vehicle"):
                if v.get("id") == "v":
                    rows.append((round(float(ts.get("time")), 1), float(v.get("PMx"))))
        cumulative = {}
        total = 0.0
        for t, pmx in rows[1:]:
            total += pmx * TS
            # a row is labeled with the begin of its step, TraCI's time after the step is its end
            cumulative[round(t + TS, 1)] = total
        previous = [0.0] * 3
        for t, values in seen:
            for p, now, before in zip(PARTS, values, previous):
                self.assertGreaterEqual(now, before, "%s at %g" % (p, t))
            previous = values
            want = cumulative.get(t, 0.0)
            self.assertAlmostEqual(sum(values), want, delta=1e-5 + 1e-9 * want, msg="t=%g" % t)
        self.assertGreater(min(previous), 1000.0)
        em = ET.parse(prefix + ".tripinfo.xml").getroot().find("tripinfo[@id='v']/emissions")
        self.assertEqual(previous, [float(em.get(f)) for f in FIELDS])


if __name__ == '__main__':
    unittest.main()
