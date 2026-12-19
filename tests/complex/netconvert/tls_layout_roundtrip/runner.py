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
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa


def convert(source, destination, *options):
    subprocess.check_call(
        [sumolib.checkBinary("netconvert"), "-s", source, "-o", destination, "--no-warnings"] + list(options),
        stdout=subprocess.DEVNULL,
    )
    program = ET.parse(destination).find(".//tlLogic[@id='32266935']")
    return program.get("tlLayout"), [(p.get("duration"), p.get("state")) for p in program.findall("phase")]


saved = convert("input_net.net.xml", "saved.net.xml", "--tls.rebuild", "--tls.layout", "incoming")
loaded = convert("saved.net.xml", "loaded.net.xml")
rebuilt = convert("loaded.net.xml", "rebuilt.net.xml", "--tls.rebuild")
overridden = convert("loaded.net.xml", "overridden.net.xml", "--tls.rebuild", "--tls.layout", "opposites")
print("Saved layout:", saved[0])
print("Reload preserved the layout and phases:", loaded == saved)
print("Rebuild used the saved layout and phases:", rebuilt == saved)
print("Overridden layout:", overridden[0])
print("Override changed the phases:", overridden[1] != saved[1])
