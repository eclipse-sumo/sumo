# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2020-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    testWheelProjection.py
# @date    2026-12-11

import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET


def main():
    # Clear any runner-specific paths before importing the installed package.
    for variable in ("PROJ_LIB", "PROJ_DATA"):
        os.environ.pop(variable, None)
    import sumo
    assert "PROJ_LIB" not in os.environ and "PROJ_DATA" not in os.environ

    filename = "netconvert.exe" if os.name == "nt" else "netconvert"
    netconvert = Path(sumo.SUMO_HOME, "bin", filename)
    with tempfile.TemporaryDirectory() as folder:
        directory = Path(folder)
        (directory / "nodes.xml").write_text(
            '<nodes><node id="a" x="9" y="52"/><node id="b" x="9.001" y="52"/></nodes>\n',
            encoding="utf-8")
        (directory / "edges.xml").write_text('<edges><edge id="ab" from="a" to="b"/></edges>\n', encoding="utf-8")
        # Launch the actual executable the same way as sumolib.checkBinary callers do.
        command = [str(netconvert), "-n", "nodes.xml", "-e", "edges.xml", "--proj", "EPSG:32632", "-o", "net.xml"]
        subprocess.run(command, cwd=directory, check=True)
        assert ET.parse(directory / "net.xml").getroot().find("location").get("projParameter") == "EPSG:32632"


if __name__ == "__main__":
    main()
