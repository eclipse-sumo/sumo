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

# @file    test_fleet.py
# @author  Justin Stewart
# @date    2026-11-20

import contextlib
import hashlib
import io
import os
import random
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emissions.moves import fleet, importer, movesdb  # noqa: E402
from emissions.moves.scenario import ClassKey  # noqa: E402
from test_running import write_dump  # noqa: E402

YEAR = 2024
SPEC_VCLASS = {11: "motorcycle", 21: "passenger", 31: "passenger", 32: "delivery", 41: "bus", 42: "bus",
               43: "coach", 51: "truck", 52: "truck", 53: "truck", 54: "truck", 61: "trailer", 62: "trailer"}


def fleet_world(fuel_cell=True):
    """A made-up county, ages 0 and 1 only. Source types 21 and 31 share HPMS type 25 (9000 miles), 52 is HPMS type 50
    (600 miles). All numbers are invented and chosen so the expected values below come out as simple fractions."""
    t = {}
    t["year"] = (["yearID", "isBaseYear"], [[YEAR, "Y"]])
    t["sourceusetype"] = (["sourceTypeID", "HPMSVtypeID"], [[21, 25], [31, 25], [52, 50]])
    t["hpmsvtypeyear"] = (["HPMSVtypeID", "yearID", "VMTGrowthFactor", "HPMSBaseYearVMT"],
                          [[25, YEAR, 0, 9000.0], [50, YEAR, 0, 600.0]])
    t["sourcetypeyear"] = (["yearID", "sourceTypeID", "salesGrowthFactor", "sourceTypePopulation", "migrationrate"],
                           [[YEAR, 21, 0, 1000.0, 1], [YEAR, 31, 0, 500.0, 1], [YEAR, 52, 0, 100.0, 1]])
    t["sourcetypeagedistribution"] = (["sourceTypeID", "yearID", "ageID", "ageFraction"],
                                      [[21, YEAR, 0, 0.6], [21, YEAR, 1, 0.4], [31, YEAR, 0, 0.5], [31, YEAR, 1, 0.5],
                                       [52, YEAR, 0, 1.0], [52, YEAR, 1, 0.0]])
    t["sourcetypeage"] = (["ageID", "sourceTypeID", "survivalRate", "relativeMAR"],
                          [[0, 21, 1.0, 1.0], [1, 21, 0.9, 0.5], [0, 31, 1.0, 2.0], [1, 31, 0.9, 1.0],
                           [0, 52, 1.0, 4.0], [1, 52, 0.9, 1.0]])
    t["roadtypedistribution"] = (["sourceTypeID", "roadTypeID", "roadTypeVMTFraction"],
                                 [[21, 5, 0.5], [21, 4, 0.5], [31, 5, 0.25], [31, 4, 0.75], [52, 5, 1.0]])
    cols = ["sourceTypeModelYearID", "sourceTypeID", "modelYearID", "fuelTypeID", "engTechID", "regClassID",
            "stmyFuelEngFraction", "stmyFraction"]
    rows = [[1, 21, 2024, 1, 1, 20, 1.0, 0.75], [2, 21, 2024, 9, 30, 20, 1.0, 0.25], [3, 21, 2023, 1, 1, 20, 1.0, 1.0],
            [4, 52, 2024, 2, 1, 47, 1.0, 1.0], [5, 52, 2023, 2, 1, 47, 1.0, 1.0]]
    if fuel_cell:
        rows += [[6, 31, 2024, 1, 1, 20, 1.0, 0.9], [7, 31, 2024, 9, 40, 20, 1.0, 0.1],
                 [8, 31, 2023, 1, 1, 20, 1.0, 1.0]]
    else:
        rows += [[6, 31, 2024, 1, 1, 20, 1.0, 1.0], [8, 31, 2023, 1, 1, 20, 1.0, 1.0]]
    t["samplevehiclepopulation"] = (cols, rows)
    return t


def single_class_world():
    """One source type, one model year, one class."""
    t = fleet_world()
    t["sourceusetype"] = (t["sourceusetype"][0], [[52, 50]])
    t["hpmsvtypeyear"] = (t["hpmsvtypeyear"][0], [[50, YEAR, 0, 600.0]])
    t["sourcetypeyear"] = (t["sourcetypeyear"][0], [[YEAR, 52, 0, 100.0, 1]])
    t["sourcetypeagedistribution"] = (t["sourcetypeagedistribution"][0], [[52, YEAR, 0, 1.0]])
    t["sourcetypeage"] = (t["sourcetypeage"][0], [[0, 52, 1.0, 4.0]])
    t["roadtypedistribution"] = (t["roadtypedistribution"][0], [[52, 5, 1.0]])
    t["samplevehiclepopulation"] = (t["samplevehiclepopulation"][0], [[4, 52, 2024, 2, 1, 47, 1.0, 1.0]])
    return t


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = fleet.main(argv)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class FleetTestBase(unittest.TestCase):
    world = staticmethod(fleet_world)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dump_path = self.path("moves.sql")
        write_dump(self.world(), self.dump_path)
        self.db = movesdb.open_dump(self.dump_path)

    def path(self, name):
        return os.path.join(self.tmp.name, name)


class TestShares(FleetTestBase):
    # HPMS 25 split: relMAR-weighted population gives type 21 16/31 and type 31 15/31 of its 9000 miles; type 52 is
    # alone in HPMS 50 and keeps all 600 miles.
    def test_shares_sum_to_one(self):
        for road in (4, 5):
            self.assertAlmostEqual(sum(fleet.source_type_shares(self.db, YEAR, road).values()), 1.0, places=12)

    def test_road_type_fraction_applied(self):
        # Road 5 takes half of 21's miles and a quarter of 31's; road 4 the rest. Without the road-type fraction
        # the two roads would give the same shares.
        v21, v31, v52 = 9000 * 16 / 31, 9000 * 15 / 31, 600.0
        on5 = fleet.source_type_shares(self.db, YEAR, 5)
        tot5 = v21 * 0.5 + v31 * 0.25 + v52
        self.assertAlmostEqual(on5[21], v21 * 0.5 / tot5, places=12)
        self.assertAlmostEqual(on5[31], v31 * 0.25 / tot5, places=12)
        self.assertAlmostEqual(on5[52], v52 / tot5, places=12)
        on4 = fleet.source_type_shares(self.db, YEAR, 4)
        tot4 = v21 * 0.5 + v31 * 0.75
        self.assertAlmostEqual(on4[21], v21 * 0.5 / tot4, places=12)
        self.assertNotIn(52, on4)   # no miles on road type 4

    def test_county_vmt_override_replaces_hpms_split(self):
        # A county that reports miles by source type (here 21: 100, 31: 300) bypasses the HPMS split; the
        # relative miles by age within a type no longer leak into the type totals.
        t = {"sourcetypeyearvmt": (["yearID", "sourceTypeID", "VMT"], [[YEAR, 21, 100.0], [YEAR, 31, 300.0]]),
             "roadtypedistribution": (["sourceTypeID", "roadTypeID", "roadTypeVMTFraction"],
                                      [[21, 5, 1.0], [31, 5, 0.5]])}
        write_dump(t, self.path("county.sql"))
        county = movesdb.open_dump(self.path("county.sql"))
        sh = fleet.source_type_shares(self.db, YEAR, 5, county_db=county)
        self.assertAlmostEqual(sh[21], 100.0 / 250.0, places=12)
        self.assertAlmostEqual(sh[31], 150.0 / 250.0, places=12)
        self.assertNotIn(52, sh)

    def test_month_and_day_scale_each_type(self):
        # Miles driven in one month and day type differ by source type (motorcycles ride more in summer and at
        # weekends). Per type: monthVMTFraction x dayVMTFraction x the sum of hourVMTFraction over the hours.
        t = {"monthvmtfraction": (["sourceTypeID", "monthID", "monthVMTFraction"],
                                  [[21, 5, 0.1], [31, 5, 0.2], [52, 5, 0.1], [31, 6, 0.9]]),
             "dayvmtfraction": (["sourceTypeID", "monthID", "roadTypeID", "dayID", "dayVMTFraction"],
                                [[21, 5, 5, 5, 0.5], [31, 5, 5, 5, 0.5], [52, 5, 5, 5, 1.0], [52, 5, 5, 2, 0.3]]),
             "hourvmtfraction": (["sourceTypeID", "roadTypeID", "dayID", "hourID", "hourVMTFraction"],
                                 [[21, 5, 5, 1, 0.5], [21, 5, 5, 2, 0.5], [31, 5, 5, 1, 1.0],
                                  [52, 5, 5, 1, 0.8], [52, 5, 5, 2, 0.2]])}
        write_dump(dict(fleet_world(), **t), self.path("temporal.sql"))
        db = movesdb.open_dump(self.path("temporal.sql"))
        v21, v31, v52 = 9000 * 16 / 31 * 0.5 * 0.05, 9000 * 15 / 31 * 0.25 * 0.1, 600.0 * 0.1
        sh = fleet.source_type_shares(db, YEAR, 5, month=5, day=5)
        self.assertAlmostEqual(sh[21], v21 / (v21 + v31 + v52), places=12)
        self.assertAlmostEqual(sh[31], v31 / (v21 + v31 + v52), places=12)
        self.assertAlmostEqual(sh[52], v52 / (v21 + v31 + v52), places=12)
        with self.assertRaisesRegex(ValueError, "together"):
            fleet.source_type_shares(db, YEAR, 5, month=5)

    def test_non_base_year_is_refused(self):
        with self.assertRaisesRegex(ValueError, "base year"):
            fleet.source_type_shares(self.db, 2030, 5)


class TestClassWeights(FleetTestBase):
    def test_class_weights_use_relative_mar(self):
        # Type 21: age 0 is 60 % of vehicles at relMAR 1.0, age 1 is 40 % at relMAR 0.5. Per mile driven the older
        # cohort is 0.2 of 0.8, not 0.4 of 1.0; the share by vehicle count would be wrong for a traffic mix.
        w = fleet.class_weights(self.db, YEAR, 21)
        self.assertEqual(set(w), {ClassKey(21, 20, 1, 1, 2024), ClassKey(21, 20, 9, 30, 2024),
                                  ClassKey(21, 20, 1, 1, 2023)})
        self.assertAlmostEqual(w[ClassKey(21, 20, 1, 1, 2024)], 0.45 / 0.8, places=12)
        self.assertAlmostEqual(w[ClassKey(21, 20, 9, 30, 2024)], 0.15 / 0.8, places=12)
        self.assertAlmostEqual(w[ClassKey(21, 20, 1, 1, 2023)], 0.2 / 0.8, places=12)
        self.assertAlmostEqual(sum(w.values()), 1.0, places=12)

    def test_zero_weight_classes_are_omitted(self):
        w = fleet.class_weights(self.db, YEAR, 52)
        self.assertEqual(set(w), {ClassKey(52, 47, 2, 1, 2024)})   # age 1 has ageFraction 0

    def test_exclude_unvalidated_renormalizes_within_type(self):
        # Type 31 holds a fuel-cell class (engTech 40) at 0.1 of the age-0 cohort. Dropping it must leave the other
        # classes summing to 1 in the same proportions, so the type's share of traffic is unchanged.
        full = fleet.class_weights(self.db, YEAR, 31)
        kept = fleet.class_weights(self.db, YEAR, 31, exclude_engtech={40})
        fc = ClassKey(31, 20, 9, 40, 2024)
        self.assertIn(fc, full)
        self.assertNotIn(fc, kept)
        self.assertAlmostEqual(sum(kept.values()), 1.0, places=12)
        for k, v in kept.items():
            self.assertAlmostEqual(v, full[k] / (1.0 - full[fc]), places=12)

    def test_fleet_mix_is_share_times_weight(self):
        mix = fleet.fleet_mix(self.db, YEAR, 5)
        self.assertAlmostEqual(sum(mix.values()), 1.0, places=12)
        shares = fleet.source_type_shares(self.db, YEAR, 5)
        for st in (21, 31, 52):
            self.assertAlmostEqual(sum(v for k, v in mix.items() if k.sourceType == st), shares[st], places=12)


class TestVTypes(FleetTestBase):
    def templates(self):
        p = self.path("templates.xml")
        with open(p, "w") as f:
            f.write('<additional><vType id="passenger" length="4.5" accel="2.6" decel="4.5" sigma="0"/>'
                    '<vType id="truck" length="7.1" accel="1.3" vClass="ignored"/></additional>')
        return p

    def vtypes(self, extra=()):
        out = self.path("vtypes.xml")
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--vtypes", out] + list(extra))
        self.assertEqual(code, 0, err)
        return ET.parse(out).getroot()

    def test_vclass_map_and_template_copy(self):
        self.assertEqual(fleet.VCLASS, SPEC_VCLASS)   # spec section 9, all 13 source types
        root = self.vtypes(["--templates", self.templates()])
        dist = root.find("vTypeDistribution")
        self.assertEqual(dist.get("id"), "moves_fleet")
        types = {t.get("id"): t for t in dist.findall("vType")}
        car = types["moves_21_20_1_1_2024"]
        self.assertEqual(car.get("emissionClass"), "MOVES/21_20_1_1_2024")
        self.assertEqual(car.get("vClass"), "passenger")
        self.assertEqual(car.get("length"), "4.5")
        self.assertEqual(car.get("sigma"), "0")
        lorry = types["moves_52_47_2_1_2024"]
        self.assertEqual(lorry.get("vClass"), "truck")     # the template's own vClass never wins
        self.assertEqual(lorry.get("length"), "7.1")
        self.assertIsNone(lorry.get("sigma"))             # truck template has none; passenger's is not borrowed
        self.assertEqual(types["moves_31_20_1_1_2023"].get("vClass"), "passenger")
        mix = fleet.fleet_mix(self.db, YEAR, 5, exclude_engtech={40})
        for k, v in mix.items():
            self.assertAlmostEqual(float(types["moves_" + k.name()].get("probability")), v, places=8)
        self.assertNotIn("moves_31_20_9_40_2024", types)   # unvalidated fuel cell dropped by default

    def test_template_children_are_copied(self):
        # a template's <param> children (device settings, ...) belong to the vType as much as its attributes do
        tpl = self.path("children.xml")
        with open(tpl, "w") as f:
            f.write('<additional><vType id="passenger" length="4.5"><param key="has.battery.device" value="true"/>'
                    '<param key="x" value="1"/></vType><vType id="truck"/></additional>')
        types = self.vtypes(["--templates", tpl]).find("vTypeDistribution").findall("vType")
        cars = [t for t in types if t.get("vClass") == "passenger"]
        self.assertTrue(cars)
        for t in cars:
            self.assertEqual([(c.tag, c.get("key"), c.get("value")) for c in t],
                             [("param", "has.battery.device", "true"), ("param", "x", "1")])
        trucks = [t for t in types if t.get("vClass") == "truck"]
        self.assertTrue(trucks)
        self.assertTrue(all(len(t) == 0 for t in trucks))

    def test_vclass_without_template_is_reported_once(self):
        # templates were given but one vClass has none: its vTypes silently get SUMO defaults otherwise
        tpl = self.path("truck_only.xml")
        with open(tpl, "w") as f:
            f.write('<additional><vType id="truck" length="7.1"/></additional>')
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--vtypes", self.path("v.xml"),
                                "--templates", tpl])
        self.assertEqual(code, 0, err)
        classes = ET.parse(self.path("v.xml")).getroot().findall(".//vType")
        self.assertGreater(len([t for t in classes if t.get("vClass") == "passenger"]), 1)
        self.assertEqual(err.count("'passenger'"), 1, err)
        self.assertNotIn("'truck'", err)
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--vtypes", self.path("v2.xml")])
        self.assertEqual(err, "")   # no templates at all is a choice, not an omission

    def test_unvalidated_kept_on_request(self):
        root = self.vtypes(["--no-exclude-unvalidated"])
        ids = {t.get("id") for t in root.iter("vType")}
        self.assertIn("moves_31_20_9_40_2024", ids)

    def test_dropped_share_is_reported(self):
        code, out, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--vtypes", self.path("v.xml")])
        self.assertEqual(code, 0, err)
        self.assertIn("excluded", out)
        self.assertIn("engTech 40", out)

    def test_excluded_share_message(self):
        # the printed figure is the share of fleet_mix (population times usage per class), so say so
        code, out, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--vtypes", self.path("v.xml")])
        self.assertEqual(code, 0, err)
        self.assertIn("% of the fleet mix", out)

    def test_custom_dist_id(self):
        root = self.vtypes(["--dist-id", "mine"])
        self.assertEqual(root.find("vTypeDistribution").get("id"), "mine")

    def test_parity_single_class(self):
        write_dump(single_class_world(), self.path("one.sql"))
        out, cls = self.path("one_vtypes.xml"), self.path("classes.txt")
        code, _, err = run_cli(["--dump", self.path("one.sql"), "--year", str(YEAR), "--vtypes", out,
                                "--classes-out", cls])
        self.assertEqual(code, 0, err)
        types = ET.parse(out).getroot().find("vTypeDistribution").findall("vType")
        self.assertEqual([(t.get("id"), float(t.get("probability"))) for t in types], [("moves_52_47_2_1_2024", 1.0)])
        # the importer reads this file as a --fleet file
        self.assertEqual(importer.read_classes(cls, True), [ClassKey(52, 47, 2, 1, 2024)])


class TestCliTemporal(FleetTestBase):
    def test_month_needs_day_type(self):
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--classes-out", self.path("c.txt"),
                                "--month", "5"])
        self.assertNotEqual(code, 0)
        self.assertIn("--day-type", err)


class TestClassesOut(FleetTestBase):
    def test_classes_out_is_importer_fleet_format(self):
        cls = self.path("classes.txt")
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--vtypes", self.path("v.xml"),
                                "--classes-out", cls])
        self.assertEqual(code, 0, err)
        keys = importer.read_classes(cls, True)
        mix = fleet.fleet_mix(self.db, YEAR, 5, exclude_engtech={40})
        self.assertEqual(set(keys), set(mix))
        with open(cls) as f:
            lines = f.read().split("\n")
        weights = {ClassKey.parse(ln.split(",")[0]): float(ln.split(",")[1]) for ln in lines if ln}
        for k, v in mix.items():
            self.assertAlmostEqual(weights[k], v, places=8)


class TestAssignment(FleetTestBase):
    def rou(self, ids, name="in.rou.xml"):
        p = self.path(name)
        with open(p, "w") as f:
            f.write('<routes>\n  <route id="r" edges="a b"/>\n')
            for i in ids:
                f.write('  <vehicle id="%s" depart="%d" route="r"/>\n' % (i, 5))
            f.write('</routes>\n')
        return p

    def assign(self, src, seed, name="out.rou.xml"):
        out = self.path(name)
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--assign-routes", src, out,
                                "--seed", str(seed)])
        self.assertEqual(code, 0, err)
        return {v.get("id"): v.get("type") for v in ET.parse(out).getroot().iter("vehicle")}

    def test_assignment_is_order_independent(self):
        # Before/after studies compare the same vehicles; a vehicle's type must not depend on file order.
        ids = ["veh%d" % i for i in range(300)]
        shuffled = ids[:]
        random.Random(7).shuffle(shuffled)
        a = self.assign(self.rou(ids), 1)
        b = self.assign(self.rou(shuffled, "shuffled.rou.xml"), 1, "out2.rou.xml")
        self.assertEqual(a, b)
        self.assertGreater(len(set(a.values())), 1)

    def test_assignment_changes_with_seed(self):
        ids = ["veh%d" % i for i in range(300)]
        src = self.rou(ids)
        a, b = self.assign(src, 1), self.assign(src, 2, "out2.rou.xml")
        self.assertNotEqual(a, b)

    def test_pick_follows_the_documented_hash(self):
        # The seed:vehID hash is the reproducibility contract between runs and tool versions.
        mix = sorted(fleet.fleet_mix(self.db, YEAR, 5, exclude_engtech={40}).items(), key=lambda kv: kv[0].name())
        for vid in ("a", "veh17", "x9"):
            u = int.from_bytes(hashlib.sha256(("5:%s" % vid).encode()).digest()[:8], "big") / 2 ** 64
            acc, expect = 0.0, mix[-1][0]
            for k, w in mix:
                acc += w
                if u < acc:
                    expect = k
                    break
            got = self.assign(self.rou([vid]), 5, "o_%s.rou.xml" % vid)
            self.assertEqual(got[vid], "moves_" + expect.name())

    def test_pick_by_bisect_matches_the_linear_scan(self):
        # the sorted cumulative list is built once; the choice must stay exactly the one of the plain scan
        mix = fleet.fleet_mix(self.db, YEAR, 5, exclude_engtech={40})
        ordered = sorted(mix.items(), key=lambda kv: kv[0].name())

        def scan(u):
            acc, chosen = 0.0, None
            for k, p in ordered:
                acc += p
                chosen = k
                if u < acc:
                    break
            return chosen
        picker = fleet.make_picker(mix, 3)
        for i in range(500):
            self.assertEqual(picker("v%d" % i), scan(fleet.unit_hash(3, "v%d" % i)), i)
        self.assertEqual(fleet.pick(mix, 3, "v7"), picker("v7"))

    def test_in_place_assignment_is_safe(self):
        src = self.rou(["a", "b", "c"])
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--assign-routes", src, src,
                                "--seed", "1"])
        self.assertEqual(code, 0, err)
        types = {v.get("id"): v.get("type") for v in ET.parse(src).getroot().iter("vehicle")}
        self.assertEqual(sorted(types), ["a", "b", "c"])
        self.assertTrue(all(t.startswith("moves_") for t in types.values()))
        self.assertEqual(os.listdir(self.tmp.name).count("in.rou.xml"), 1)
        self.assertEqual([f for f in os.listdir(self.tmp.name) if f.endswith(".tmp") or f.startswith("tmp")], [])

    def test_failed_assignment_leaves_the_destination_untouched(self):
        # an error (here a flow) must not truncate the file the user named as output, which may be the input
        src = self.path("f.rou.xml")
        text = '<routes><flow id="f1" begin="0" end="100" number="10" route="r"/></routes>'
        with open(src, "w") as f:
            f.write(text)
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--assign-routes", src, src,
                                "--seed", "1"])
        self.assertEqual(code, 1)
        with open(src) as f:
            self.assertEqual(f.read(), text)
        self.assertEqual(sorted(os.listdir(self.tmp.name)), ["f.rou.xml", "moves.sql"])

    def test_assignment_keeps_other_attributes_and_comments(self):
        src = self.path("c.rou.xml")
        with open(src, "w") as f:
            f.write('<routes><!-- keep me --><vehicle id="v1" depart="3" route="r" type="old"/></routes>')
        out = self.path("c_out.rou.xml")
        self.assertEqual(run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--assign-routes", src, out,
                                  "--seed", "1"])[0], 0)
        with open(out) as f:
            text = f.read()
        self.assertIn("keep me", text)
        v = ET.parse(out).getroot().find("vehicle")
        self.assertEqual((v.get("depart"), v.get("route")), ("3", "r"))
        self.assertTrue(v.get("type").startswith("moves_"))

    def test_attribute_values_with_markup_are_kept(self):
        """'>' is legal inside an attribute value and ' type=' or ' id=' may appear inside another attribute's value:
        the type must be set on the vehicle itself (not inside the value, which would corrupt the file or leave the
        old type) and every other attribute kept as it was; a vehicle inside CDATA is text, not a vehicle."""
        src = self.path("gt.rou.xml")
        with open(src, "w") as f:
            f.write('<routes>\n  <route id="r" edges="a b"/>\n'
                    '  <vehicle id="v1" note="x>y" depart="3" route="r"/>\n'
                    '  <vehicle id="v2" note=" type=\'decoy\' id=\'fake\'" type="old" depart="3" route="r"/>\n'
                    '  <trip id="t1" note="a>b" depart="4" from="a" to="b"></trip>\n'
                    '  <param key="k"><![CDATA[<vehicle id="c" depart="0">]]></param>\n'
                    '</routes>\n')
        out = self.path("gt_out.rou.xml")
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--assign-routes", src, out,
                                "--seed", "1"])
        self.assertEqual(code, 0, err)
        root = ET.parse(out).getroot()
        got = {v.get("id"): v for v in root if v.tag in ("vehicle", "trip")}
        self.assertEqual(set(got), {"v1", "v2", "t1"})
        self.assertEqual(got["v1"].get("note"), "x>y")
        self.assertEqual(got["v2"].get("note"), " type='decoy' id='fake'")
        self.assertEqual(got["t1"].get("note"), "a>b")
        pick = fleet.make_picker(fleet.fleet_mix(self.db, YEAR), 1)
        for vid, v in got.items():
            self.assertEqual(v.get("type"), "moves_" + pick(vid).name(), vid)    # picked by the real id
        with open(out) as f:
            self.assertIn('<![CDATA[<vehicle id="c" depart="0">]]>', f.read())

    def test_flows_are_refused(self):
        src = self.path("f.rou.xml")
        with open(src, "w") as f:
            f.write('<routes><flow id="f1" begin="0" end="100" number="10" route="r"/>'
                    '<vehicle id="v1" depart="0" route="r"/>'
                    '<flow id="f2" begin="0" end="9" number="3" route="r"/></routes>')
        out = self.path("f_out.rou.xml")
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--assign-routes", src, out,
                                "--seed", "1"])
        self.assertEqual(code, 1)
        self.assertIn("f1", err)
        self.assertIn("f2", err)
        self.assertFalse(os.path.exists(out))

    def test_seed_is_required_with_assign_routes(self):
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--assign-routes",
                                self.rou(["a"]), self.path("o.xml")])
        self.assertNotEqual(code, 0)
        self.assertIn("--seed", err)


class TestKeepVariants(FleetTestBase):
    """--keep-variants: a route file derives passenger_L (startupDelay) and passenger_J (impatience) from its base
    type passenger; the assignment must not lose what makes them different, whatever MOVES class a vehicle gets."""

    ROUTES = (
        '<routes>\n'
        '  <vType id="passenger" length="4.5" accel="2.6" sigma="0.5" startupDelay="0"/>\n'
        '  <vType id="passenger_L" length="4.2" accel="2.6" sigma="0.5" startupDelay="1" color="red"/>\n'
        '  <vType id="passenger_J" length="4.5" accel="2.6" sigma="0.5" startupDelay="0" impatience="0.5">\n'
        '    <param key="turn" value="J"/>\n  </vType>\n'
        '  <vType id="passenger_unused" length="4.5" impatience="0.9"/>\n'
        '  <vType id="truck" length="7.1" accel="1.3"/>\n'
        '  <route id="r" edges="a b"/>\n%s</routes>\n')

    def routes(self, assignments, more=""):
        """assignments: [(vehicle id, original type or None)]; more is further vType elements"""
        body = "".join('  <vehicle id="%s"%s depart="5" route="r"/>\n' % (i, ' type="%s"' % t if t else "")
                       for i, t in assignments)
        path = self.path("in.rou.xml")
        with open(path, "w") as f:
            f.write((self.ROUTES % body).replace("  <route ", more + "  <route "))
        return path

    def assign(self, assignments, *extra, name="out.rou.xml", more=""):
        src = self.routes(assignments, more)
        out = self.path(name)
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--templates", src,
                                "--assign-routes", src, out, "--seed", "4"] + list(extra))
        self.assertEqual(code, 0, err)
        root = ET.parse(out).getroot()
        return root, {v.get("id"): v.get("type") for v in root.iter("vehicle")}, err

    def mixed(self):
        kinds = [None, "passenger", "passenger_L", "passenger_J", "truck"]
        return [("v%d" % i, kinds[i % len(kinds)]) for i in range(300)]

    def test_variants_keep_their_differences_on_the_moves_class(self):
        veh = self.mixed()
        root, got, err = self.assign(veh, "--keep-variants")
        _, plain, _ = self.assign(veh, name="plain.rou.xml")
        out_types = {t.get("id"): t for t in root.iter("vType")}
        original = dict(veh)
        checked = {"_L": 0, "_J": 0}
        for vid, t in got.items():
            orig = original[vid]
            if orig in (None, "passenger", "truck"):
                self.assertEqual(t, plain[vid], vid)   # not variants: exactly what they got without the option
                continue
            suffix = orig[orig.index("_"):]
            self.assertEqual(t, plain[vid] + suffix, vid)   # the class is the one the hash gives, plus the suffix
            v = out_types[t]
            klass = ClassKey.parse(plain[vid][len("moves_"):])
            self.assertEqual(v.get("emissionClass"), "MOVES/" + klass.name())
            self.assertEqual(v.get("vClass"), SPEC_VCLASS[klass.sourceType])
            # the template of the MOVES class supplies its size, the variant only what is different
            self.assertEqual(v.get("length"), "4.5" if v.get("vClass") == "passenger" else "7.1", vid)
            self.assertIsNone(v.get("probability"))
            if orig == "passenger_L":
                self.assertEqual((v.get("startupDelay"), v.get("color")), ("1", "red"))
                self.assertIsNone(v.get("impatience"))
            if orig == "passenger_J":
                self.assertEqual(v.get("impatience"), "0.5")
                # the base attribute comes from the MOVES class's template, which a truck does not share
                self.assertEqual(v.get("startupDelay"), "0" if v.get("vClass") == "passenger" else None)
                self.assertEqual([(c.tag, c.get("key"), c.get("value")) for c in v], [("param", "turn", "J")])
            self.assertRegex(t, r"^moves_\d+_\d+_\d+_\d+_\d+" + suffix + "$")   # moves_<class><suffix>
            checked[suffix] = checked.get(suffix, 0) + 1
        self.assertGreater(checked["_L"], 20)
        self.assertGreater(checked["_J"], 20)
        self.assertEqual(err, "")

    def test_only_used_variants_are_written_and_before_the_first_vehicle(self):
        veh = self.mixed()
        root, got, _ = self.assign(veh, "--keep-variants")
        written = {t.get("id") for t in root.iter("vType") if t.get("id").startswith("moves_")}
        self.assertEqual(written, {t for vid, t in got.items() if dict(veh)[vid] and "_" in dict(veh)[vid]})
        self.assertGreater(len(written), 3)
        self.assertFalse(any("unused" in t for t in written))
        order = [e.tag + ":" + (e.get("id") or "") for e in root]
        first_vehicle = next(i for i, e in enumerate(order) if e.startswith("vehicle"))
        for w in written:
            self.assertLess(order.index("vType:" + w), first_vehicle)
        self.assertEqual(len([t for t in root.iter("vType") if t.get("id") in written]), len(written))   # once each

    def test_nothing_is_added_when_no_vehicle_has_a_variant(self):
        root, got, _ = self.assign([("a", None), ("b", "passenger"), ("c", "truck")], "--keep-variants")
        self.assertEqual({t.get("id") for t in root.iter("vType")},
                         {"passenger", "passenger_L", "passenger_J", "passenger_unused", "truck"})
        self.assertTrue(all(t.startswith("moves_") for t in got.values()))

    def test_without_the_option_variants_are_dropped_with_a_warning(self):
        veh = self.mixed()
        root, got, err = self.assign(veh)
        self.assertEqual({t for t in got.values() if t.count("_") > 5}, set())   # no suffixes
        self.assertEqual(len([t for t in root.iter("vType") if t.get("id").startswith("moves_")]), 0)
        self.assertIn("--keep-variants", err)
        self.assertIn("passenger_L", err)
        self.assertIn("passenger_J", err)
        self.assertNotIn("passenger_unused", err)

    def test_classes_do_not_depend_on_the_option_or_the_variants(self):
        # the hash of seed and vehicle id alone decides the class: before/after studies compare the same vehicles
        veh = self.mixed()
        _, kept, _ = self.assign(veh, "--keep-variants")
        _, plain, _ = self.assign(veh, name="plain.rou.xml")
        _, shuffled, _ = self.assign(list(reversed(veh)), "--keep-variants", name="rev.rou.xml")
        base = {v: re.match(r"moves_(\d+(?:_\d+){4})", t).group(1) for v, t in kept.items()}
        self.assertEqual(base, {v: t[len("moves_"):] for v, t in plain.items()})
        self.assertEqual(kept, shuffled)

    def test_same_suffix_with_different_meanings_is_told_apart_by_template(self):
        # passenger_L adds startupDelay 1 and a color, truck_L adds startupDelay 2: one id for both would be wrong
        root, got, _ = self.assign([("a", "passenger_L"), ("b", "truck_L")] * 60, "--keep-variants",
                                   more='  <vType id="truck_L" length="7.1" accel="1.3" startupDelay="2"/>\n')
        ids = {t for t in got.values()}
        self.assertTrue(all(t.endswith("_L_passenger") or t.endswith("_L_truck") for t in ids), ids)
        out = {t.get("id"): t for t in root.iter("vType")}
        for t in ids:
            self.assertEqual(out[t].get("startupDelay"), "1" if t.endswith("passenger") else "2")

    def test_keep_variants_needs_assign_routes(self):
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--classes-out", self.path("c.txt"),
                                "--keep-variants"])
        self.assertNotEqual(code, 0)
        self.assertIn("--assign-routes", err)


class TestFlowRefusal(FleetTestBase):
    def test_a_flow_stops_the_run_before_any_output_file_is_written(self):
        # --vtypes and --classes-out come first in the tool, so they used to be on disk when the flow was found
        src = self.path("f.rou.xml")
        with open(src, "w") as f:
            f.write('<routes><flow id="f1" begin="0" end="100" number="10" route="r"/></routes>')
        names = {n: self.path(n) for n in ("v.xml", "c.txt", "o.rou.xml")}
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--vtypes", names["v.xml"],
                                "--classes-out", names["c.txt"], "--assign-routes", src, names["o.rou.xml"],
                                "--seed", "1"])
        self.assertEqual(code, 1)
        self.assertIn("f1", err)
        self.assertEqual(sorted(os.listdir(self.tmp.name)), ["f.rou.xml", "moves.sql"])


class TestCliScenario(FleetTestBase):
    """main() with --month/--day-type and --county-db: the arguments must reach the source type shares."""

    def temporal(self):
        t = {"monthvmtfraction": (["sourceTypeID", "monthID", "monthVMTFraction"],
                                  [[21, 5, 0.1], [31, 5, 0.2], [52, 5, 0.1]]),
             "dayvmtfraction": (["sourceTypeID", "monthID", "roadTypeID", "dayID", "dayVMTFraction"],
                                [[21, 5, 5, 5, 0.5], [31, 5, 5, 5, 0.5], [52, 5, 5, 5, 1.0],
                                 [21, 5, 5, 2, 0.1], [31, 5, 5, 2, 0.1], [52, 5, 5, 2, 0.3]]),
             "hourvmtfraction": (["sourceTypeID", "roadTypeID", "dayID", "hourID", "hourVMTFraction"],
                                 [[21, 5, 5, 1, 1.0], [31, 5, 5, 1, 1.0], [52, 5, 5, 1, 1.0],
                                  [21, 5, 2, 1, 1.0], [31, 5, 2, 1, 1.0], [52, 5, 2, 1, 1.0]])}
        write_dump(dict(fleet_world(), **t), self.dump_path)

    def shares(self, *extra):
        out = self.path("c.txt")
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--classes-out", out] + list(extra))
        self.assertEqual(code, 0, err)
        with open(out) as f:
            weights = {ClassKey.parse(ln.split(",")[0]): float(ln.split(",")[1]) for ln in f if ln.strip()}
        return {st: sum(w for k, w in weights.items() if k.sourceType == st) for st in (21, 31, 52)}

    def test_weekday_and_weekend_give_the_shares_of_their_own_day_type(self):
        self.temporal()
        v21, v31, v52 = 9000 * 16 / 31 * 0.5, 9000 * 15 / 31 * 0.25, 600.0

        def expect(m21, m31, m52):
            w = (v21 * m21, v31 * m31, v52 * m52)
            return {21: w[0] / sum(w), 31: w[1] / sum(w), 52: w[2] / sum(w)}
        for day, want in (("weekday", expect(0.1 * 0.5, 0.2 * 0.5, 0.1 * 1.0)),
                          ("weekend", expect(0.1 * 0.1, 0.2 * 0.1, 0.1 * 0.3))):
            got = self.shares("--month", "5", "--day-type", day)
            for st in want:
                self.assertAlmostEqual(got[st], want[st], places=8, msg=(day, st))
        wd, we = self.shares("--month", "5", "--day-type", "weekday"), self.shares("--month", "5",
                                                                                   "--day-type", "weekend")
        self.assertGreater(abs(wd[52] - we[52]), 0.05)   # the day type really changes the mix
        self.assertEqual(self.shares()[21], self.shares()[21])
        year = self.shares()
        self.assertNotAlmostEqual(year[52], wd[52], places=3)   # and so does asking for a month at all

    def test_county_db_overrides_the_default_tables(self):
        county = {"sourcetypeyearvmt": (["yearID", "sourceTypeID", "VMT"], [[YEAR, 21, 100.0], [YEAR, 31, 300.0]]),
                  "roadtypedistribution": (["sourceTypeID", "roadTypeID", "roadTypeVMTFraction"],
                                           [[21, 5, 1.0], [31, 5, 0.5]])}
        write_dump(county, self.path("county.sql"))
        got = self.shares("--county-db", self.path("county.sql"))
        self.assertAlmostEqual(got[21], 100.0 / 250.0, places=8)
        self.assertAlmostEqual(got[31], 150.0 / 250.0, places=8)
        self.assertEqual(got[52], 0.0)
        self.assertGreater(self.shares()[52], 0.0)   # the default dump has trucks: the county really replaced it


NET = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sim", "two.net.xml")   # in -> slow|fast -> out


class TestStarts(FleetTestBase):
    """--starts inner: a vehicle that departs from the middle of the network (a parked car pulling out) has a start
    exhaust; one that enters at the network's border is already warm from upstream and must not get one."""

    ROUTES = (
        '<routes>\n'
        '  <vType id="passenger" length="4.5"/>\n'
        '  <vType id="passenger_L" length="4.2" startupDelay="1"/>\n'
        '  <route id="through" edges="in slow out"/>\n'
        '  <route id="inner" edges="slow out"/>\n'
        '  <vehicle id="edge_ref" depart="1" route="through"/>\n'
        '  <vehicle id="inner_ref" type="passenger_L" depart="2" route="inner"/>\n'
        '  <vehicle id="inner_embedded" depart="3">\n'
        '    <route edges="fast out"/>\n    <stop lane="out_0" duration="5"/>\n  </vehicle>\n'
        '  <vehicle id="edge_embedded" depart="4"><route edges="in fast out"/></vehicle>\n'
        '  <trip id="inner_trip" depart="5" from="fast" to="out"/>\n'
        '  <trip id="edge_trip" depart="6" from="in" to="out"/>\n'
        '</routes>\n')
    INNER = {"inner_ref", "inner_embedded", "inner_trip"}

    def run_starts(self, routes=None, *extra):
        src = self.path("in.rou.xml")
        with open(src, "w") as f:
            f.write(routes or self.ROUTES)
        out = self.path("out.rou.xml")
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--assign-routes", src, out,
                                "--seed", "3"] + list(extra))
        return code, err, out

    @staticmethod
    def marked(path):
        root = ET.parse(path).getroot()
        return {v.get("id") for v in root.iter() if v.tag in ("vehicle", "trip")
                for c in v if c.tag == "param" and c.get("key") == "moves.start" and c.get("value") == "true"}

    def test_starts_inner_marks_only_inner_origins(self):
        code, err, out = self.run_starts(None, "--starts", "inner", "--net", NET)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.marked(out), self.INNER)
        root = ET.parse(out).getroot()
        embedded = [v for v in root.iter("vehicle") if v.get("id") == "inner_embedded"][0]
        self.assertEqual([c.tag for c in embedded].count("route"), 1)    # existing children are kept
        self.assertEqual([c.tag for c in embedded].count("stop"), 1)
        self.assertEqual(len([c for c in embedded if c.tag == "param"]), 1)

    def test_starts_inner_with_markup_in_attribute_values(self):
        """A '>' inside an attribute value must not cut the vehicle's tag short: the start param goes after the whole
        opening tag (not inside the value) and the attribute is kept."""
        routes = self.ROUTES.replace('id="inner_ref"', 'id="inner_ref" note="a>b"').replace(
            'id="inner_trip"', 'id="inner_trip" note="c>d"')
        code, err, out = self.run_starts(routes, "--starts", "inner", "--net", NET)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.marked(out), self.INNER)
        notes = {v.get("id"): v.get("note") for v in ET.parse(out).getroot() if v.get("note")}
        self.assertEqual(notes, {"inner_ref": "a>b", "inner_trip": "c>d"})

    def test_starts_default_marks_nothing(self):
        code, err, out = self.run_starts()
        self.assertEqual(code, 0, err)
        self.assertEqual(self.marked(out), set())
        with open(out) as f:
            self.assertNotIn("moves.start", f.read())

    def test_starts_inner_requires_net(self):
        code, _, err = run_cli(["--dump", self.dump_path, "--year", str(YEAR), "--assign-routes",
                                self.path("a"), self.path("b"), "--seed", "1", "--starts", "inner"])
        self.assertEqual(code, 2)
        self.assertIn("--net", err)

    def test_edge_entry_routes_get_no_start(self):
        # every vehicle enters at the border, as in a corridor study whose routes all begin at a boundary edge
        routes = ('<routes><route id="r" edges="in slow out"/>'
                  '<vehicle id="a" depart="1" route="r"/><vehicle id="b" depart="2" route="r"/></routes>')
        code, err, out = self.run_starts(routes, "--starts", "inner", "--net", NET)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.marked(out), set())

    def test_starts_inner_works_with_keep_variants(self):
        code, err, out = self.run_starts(None, "--starts", "inner", "--net", NET, "--keep-variants")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.marked(out), self.INNER)
        root = ET.parse(out).getroot()
        variant = [v for v in root.iter("vehicle") if v.get("id") == "inner_ref"][0]
        self.assertTrue(variant.get("type").endswith("_L"))             # the variant survived the marking
        moved = [t for t in root.findall("vType") if t.get("id") == variant.get("type")]
        self.assertEqual([t.get("startupDelay") for t in moved], ["1"])

    def test_unresolvable_origin_is_refused_before_any_output(self):
        for routes, word in (('<routes><vehicle id="x" depart="1" route="nowhere"/></routes>', "nowhere"),
                             ('<routes><route id="r" edges="ghost out"/><vehicle id="x" depart="1" route="r"/>'
                              '</routes>', "ghost")):
            code, err, out = self.run_starts(routes, "--starts", "inner", "--net", NET)
            self.assertEqual(code, 1)
            self.assertIn(word, err)
            self.assertFalse(os.path.exists(out))

    def test_depart_edge_is_refused(self):
        # departEdge="1" departs from 'slow', an inner edge, although the route begins at the border edge 'in':
        # judging the first route edge would silently miss the start, so the vehicle is refused, naming it
        routes = ('<routes><route id="r" edges="in slow out"/>'
                  '<vehicle id="mid" depart="1" route="r" departEdge="1"/></routes>')
        code, err, out = self.run_starts(routes, "--starts", "inner", "--net", NET)
        self.assertEqual(code, 1)
        self.assertIn("mid", err)
        self.assertIn("departEdge", err)
        self.assertFalse(os.path.exists(out))
        code, err, out = self.run_starts(routes)   # without --starts inner the attribute is no concern
        self.assertEqual(code, 0, err)


class TestDistribution(FleetTestBase):
    def test_picked_classes_follow_the_mix(self):
        # the hash must spread vehicles by the shares of the mix, not only differently per id
        mix = fleet.fleet_mix(self.db, YEAR, 5, exclude_engtech={40})
        pick_for = fleet.make_picker(mix, 11)
        n = 20000
        counts = {}
        for i in range(n):
            counts[pick_for("veh%d" % i)] = counts.get(pick_for("veh%d" % i), 0) + 1
        for k, p in mix.items():
            sigma = (p * (1 - p) / n) ** 0.5
            self.assertLess(abs(counts.get(k, 0) / n - p), 5 * sigma + 1e-9, k.name())


if __name__ == "__main__":
    unittest.main()
