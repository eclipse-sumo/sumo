#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    runner.py

import os
import shutil
import subprocess
import sys
from pathlib import Path


def run_case(label, args):
    try:
        result = subprocess.run([sys.executable, script] + args, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, text=True, timeout=10, check=False)
    except subprocess.TimeoutExpired:
        print(label, "timed out")
        return
    print(label, result.returncode)
    if label == "mixed":
        print("failed jobs", result.stderr.count("failed with exit status"))
    elif label != "success":
        print("diagnostic", bool(result.stderr), "traceback", "Traceback" in result.stderr)


home = Path(os.environ["SUMO_HOME"])
script = str(home / "tools/runSeeds.py")
fixtures = home / "tests/tools/misc/runSeeds"
shutil.copyfile(fixtures / "net.net.xml", "seed_input.net.xml")
shutil.copyfile(fixtures / "input_routes.rou.xml", "seed_input.rou.xml")
config = (fixtures / "sim.sumocfg").read_text(encoding="utf-8")
Path("sim.sumocfg").write_text(config.replace("net.net.xml", "seed_input.net.xml")
                              .replace("input_routes.rou.xml", "seed_input.rou.xml"), encoding="utf-8")
Path("bad.sumocfg").write_text(
    '<configuration><input><net-file value="missing.net.xml"/></input></configuration>')

run_case("success", ["-k", "sim.sumocfg", "--threads", "2", "--seeds", "0:2"])
run_case("mixed", ["-k", "sim.sumocfg,bad.sumocfg", "--threads", "2", "--seeds", "0:2"])
print("completed jobs", len(list(Path("sim").glob("*.stats.xml"))))
run_case("missing configuration", ["-k", "missing.sumocfg"])
run_case("missing application", ["-k", "sim.sumocfg", "-a", "runSeeds-unavailable-test-executable"])
run_case("zero threads", ["-k", "sim.sumocfg", "--threads", "0", "--seeds", "0"])
run_case("invalid seed step", ["-k", "sim.sumocfg", "--seeds", "0:4:0"])
run_case("empty seed range", ["-k", "sim.sumocfg", "--seeds", "4:4"])
