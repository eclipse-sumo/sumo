#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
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
# @author  Mark Colley
# @date    2026-12-04

import os
from pathlib import Path
import re
import subprocess
import sys

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))
import sumolib  # noqa

applications = [sumolib.checkBinary(name) for name in ("sumo", "netconvert", "netgenerate")]
subprocess.run([sys.executable, str(sumo_home / "tools/build_config/templates.py"),
                "templates.h"] + applications, capture_output=True, check=True)
header = Path("templates.h").read_text(encoding="utf-8")
registered = re.findall(r'^TemplateTool\("[^"]+", "([^"]+)",', header, flags=re.MULTILINE)
assert len(set(registered)) == len(registered)
for tool in ("detector/analyzeFlows.py", "detector/flow2POI.py", "detector/flowConservation.py",
             "net/diffMerge.py", "net/netdiff.py", "osmWebWizard.py"):
    print(tool, "registered" if "tools/" + tool in registered else "absent")
