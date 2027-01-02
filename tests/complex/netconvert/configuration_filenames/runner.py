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
import shutil
import subprocess
import sys
from xml.etree import ElementTree

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa


netconvert = sumolib.checkBinary("netconvert")


def run(args):
    return subprocess.call([netconvert, *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


assert run(["-n", "input_nodes.nod.xml", "-e", "input_edges.edg.xml", "-o", "base.net.xml"]) == 0
os.environ["CONFIG_FILENAME"] = "Road"
config = os.path.abspath("input.netccfg")
saved_config = os.path.abspath("saved.netccfg")
saved_again_config = os.path.abspath("saved_again.netccfg")


def roundtrip(configuration, relative):
    ElementTree.ElementTree(configuration).write(config, encoding="utf-8")
    return [run(["-c", config]),
            run(["-c", config, "-C", saved_config, "--save-configuration.relative", relative]),
            run(["-c", saved_config]),
            run(["-c", saved_config, "-C", saved_again_config]),
            run(["-c", saved_again_config])]


for relative in ("false", "true"):
    for label, filename, value in (
            ("literal space", "Road map.net.xml", "Road map.net.xml"),
            ("encoded space", "Road map.net.xml", "Road%20map.net.xml"),
            ("encoded percent", "Road%20map.net.xml", "Road%2520map.net.xml"),
            ("encoded semicolon", "Road;map.net.xml", "Road%3Bmap.net.xml"),
            ("environment", "Road map.net.xml", "${CONFIG_FILENAME}%20map.net.xml")):
        shutil.copyfile("base.net.xml", filename)
        root = ElementTree.Element("configuration")
        ElementTree.SubElement(ElementTree.SubElement(root, "input"), "sumo-net-file", value=value)
        ElementTree.SubElement(ElementTree.SubElement(root, "output"), "output-file", value="converted.net.xml")
        results = roundtrip(root, relative)
        values = ElementTree.parse("saved.netccfg").find("input/sumo-net-file").get("value")
        environment_retained = "${CONFIG_FILENAME}" in values if label == "environment" else True
        print("relative=%s %s: %s environment retained=%s" % (
            relative, label, results, environment_retained))
        os.remove(filename)

for filename, node in zip(("First nodes.nod.xml", "Second nodes.nod.xml"),
                          ElementTree.parse("input_nodes.nod.xml").getroot()):
    nodes = ElementTree.Element("nodes")
    nodes.append(node)
    ElementTree.ElementTree(nodes).write(filename)
root = ElementTree.Element("configuration")
inputs = ElementTree.SubElement(root, "input")
ElementTree.SubElement(inputs, "node-files", value="First%20nodes.nod.xml,Second%20nodes.nod.xml")
ElementTree.SubElement(inputs, "edge-files", value="input_edges.edg.xml")
ElementTree.SubElement(ElementTree.SubElement(root, "output"), "output-file", value="converted.net.xml")
print("encoded filename list:", roundtrip(root, "true"))

shutil.copyfile("base.net.xml", "Road%20map.net.xml")
saved = run(["-s", "Road%20map.net.xml", "-C", "command_line.netccfg", "-o", "converted.net.xml"])
loaded = run(["-c", "command_line.netccfg"])
print("command line literal percent:", [saved, loaded])
