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

import math
import os
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

root = Path(os.environ["SUMO_HOME"])
sys.path.insert(0, str(root / "tools"))
import sumolib

binary = Path(sumolib.checkBinary("sumo")).resolve()
env = dict(os.environ, PATH=str(binary.parent) + os.pathsep + os.environ.get("PATH", ""))
archive_files = {binary: "sumo.exe" if os.name == "nt" else "sumo"}
if os.name == "nt":
    archive_files.update((dll, dll.name) for dll in binary.parent.glob("*.dll"))

history = Path("history")
for name in ("binv1_29_0+0010-a1b2c3d4", "binv1_29_0+0002-d4c3b2a1", "binv1_9_0"):
    directory = history / name
    directory.mkdir(parents=True)
    for file, name in archive_files.items():
        archived = directory / name
        try:
            os.link(file, archived)
        except OSError:
            shutil.copy2(file, archived)
(history / "bin-incomplete").mkdir()

configuration = ET.Element("configuration")
ET.SubElement(ET.SubElement(configuration, "input"), "net-file",
              value=str(root / "tests/complex/sumo/max_depart/net.net.xml"))
ET.SubElement(ET.SubElement(configuration, "time"), "end", value="1")
ET.ElementTree(configuration).write("short.sumocfg", encoding="utf-8")

tool = root / "tools/build_config/performance.py"
options = [sys.executable, str(tool), "short.sumocfg", "-d", str(history)]
result = subprocess.run(options + ["-r", "1"], env=env, capture_output=True, text=True, check=True)
rows = [row.split() for row in result.stdout.splitlines()]
print("versions:", *[version for version, _, _ in rows])
print("non-negative CPU time:", bool(rows) and all(math.isfinite(float(cpu)) and float(cpu) >= 0
                                                for _, cpu, _ in rows))

invalid = subprocess.run(options + ["-r", "0"], env=env, capture_output=True, text=True, check=False)
print("zero repeats rejected:", invalid.returncode != 0 and not invalid.stdout)

broken = subprocess.run([sys.executable, str(tool), "missing.sumocfg", "-d", str(history), "-r", "1"],
                        env=env, capture_output=True, text=True, check=False)
print("failed simulation rejected:", broken.returncode != 0 and not broken.stdout)
