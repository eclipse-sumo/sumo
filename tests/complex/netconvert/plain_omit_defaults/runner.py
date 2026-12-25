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

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-25

"""
write plain files without the values of the edge types and rebuild the network
with the written configuration, before and after changing the type file.
The option is ignored for the OSM input itself.
"""

import difflib
import os
import re
import subprocess
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa

netconvert = sumolib.checkBinary('netconvert')


def read(fname):
    with open(fname) as f:
        return re.sub("<!--.*?-->", "", f.read(), flags=re.DOTALL)


def printEdges(fname):
    print("\n".join(re.findall("<edge .*>", read(fname))))
    sys.stdout.flush()


if subprocess.call([netconvert, "--osm-files", "osm.xml", "-o", "osm.net.xml",
                    "--plain-output-prefix", "imported", "--plain-output.omit-defaults"]) == 0:
    printEdges("imported.edg.xml")

    subprocess.call([netconvert, "-s", "osm.net.xml", "-o", "direct.net.xml",
                     "--plain-output-prefix", "plain", "--plain-output.omit-defaults"])
    printEdges("plain.edg.xml")

    subprocess.call([netconvert, "-c", "plain.netccfg", "-o", "rebuilt.net.xml"])
    sys.stdout.writelines(difflib.unified_diff(read("direct.net.xml").splitlines(True),
                                               read("rebuilt.net.xml").splitlines(True), n=0))

    types = re.sub(' speed="[^"]*"', ' speed="10"', read("plain.typ.xml").strip())
    with open("plain.typ.xml", "w") as f:
        f.write(types)
    sys.stdout.flush()
    subprocess.call([netconvert, "-c", "plain.netccfg", "-o", "changed.net.xml"])
    for edge in sumolib.net.readNet("changed.net.xml").getEdges():
        print(edge.getID(), edge.getType(), [lane.getSpeed() for lane in edge.getLanes()])
