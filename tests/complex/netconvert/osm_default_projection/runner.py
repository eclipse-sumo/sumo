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

import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa

netconvert = sumolib.checkBinary("netconvert")
osm = Path(os.environ["TEXTTEST_HOME"]) / "netconvert/import/OSM/sidewalks/left_separate/osm.xml"
help_text = subprocess.check_output([netconvert, "--help"], universal_newlines=True)
projection = "--proj.utm" if "--proj.utm" in help_text else "--simple-projection"
for name, options in (("automatic.xml", []), ("explicit.xml", [projection])):
    result = subprocess.run([netconvert, "--osm-files", str(osm), "-o", name] + options,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if result.returncode:
        sys.exit(result.stdout)

automatic = ET.parse("automatic.xml").getroot()
explicit = ET.parse("explicit.xml").getroot()
assert automatic.find('edge[@id="101"]') is not None
assert ET.tostring(automatic) == ET.tostring(explicit)
print("The automatic and explicit projections produce the same network.")
