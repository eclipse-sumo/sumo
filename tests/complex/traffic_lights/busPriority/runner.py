#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2024-2026 German Aerospace Center (DLR) and others.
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
# @author  Sasan Amini
# @date    2024-07-17

"""
End-to-end simulation tests for tools/tls/busPriority.py covering:
1. Conflicting-phase preemption
2. Green extension during own green phase (default and route-aware nextEdges)
3. Protected left-turn preemption against oncoming traffic
4. Known limitation: simultaneous conflicting buses from two approaches
"""
from __future__ import absolute_import
from __future__ import print_function

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

SUMO_HOME = os.environ.get(
    "SUMO_HOME",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
)
sys.path.append(os.path.join(SUMO_HOME, "tools"))

import sumolib  # noqa

SUMO_BINARY = sumolib.checkBinary("sumo")
TOOL_PATH = os.path.join(SUMO_HOME, "tools", "tls", "busPriority.py")
NET_FILE = "input_net.net.xml"
BASE_TLS_FILE = "input_additional.add.xml"


def generate_priority_file(output_file, extra_args=None):
    if not os.path.exists(TOOL_PATH):
        sys.exit("Missing tool: tools/tls/busPriority.py")
    cmd = [
        sys.executable, TOOL_PATH,
        "-n", NET_FILE,
        "-a", BASE_TLS_FILE,
        "-o", output_file,
        "--vtypes", "busType",
    ]
    if extra_args:
        cmd.extend(extra_args)
    subprocess.check_call(cmd)


def run_scenario(name, routes_xml, add_file):
    route_file = "%s.rou.xml" % name
    trip_file = "%s.tripinfo.xml" % name
    switch_file = "%s.tls_switch.xml" % name
    event_file = "%s.event.add.xml" % name

    with open(route_file, "w") as outf:
        outf.write(routes_xml)
    with open(event_file, "w") as outf:
        outf.write(
            '<additional>\n'
            '    <timedEvent type="SaveTLSSwitchStates" source="C" dest="%s"/>\n'
            '</additional>\n' % switch_file
        )

    with open(os.devnull, "w") as devnull:
        subprocess.check_call([
            SUMO_BINARY,
            "-n", NET_FILE,
            "-r", route_file,
            "-a", "%s,%s" % (add_file, event_file),
            "--tripinfo-output", trip_file,
            "--no-step-log",
            "--no-duration-log",
            "--xml-validation", "always",
        ], stdout=devnull)

    buses = {}
    tree = ET.parse(trip_file)
    for ti in tree.findall("tripinfo"):
        if ti.attrib.get("vType") == "busType":
            buses[ti.attrib["id"]] = (
                float(ti.attrib["waitingTime"]),
                float(ti.attrib["timeLoss"]),
            )
    sw_tree = ET.parse(switch_file)
    prio_states = []
    for sw in sw_tree.findall("tlsState"):
        st = sw.attrib["state"]
        if st in ("rrrrGGrr", "rrGGrrrr", "yyrrGgrr", "rryyrryy", "yyrryyrr"):
            prio_states.append("%d:%s" % (int(round(float(sw.attrib["time"]))), st))
    return buses, prio_states


COMMON_HEADER = (
    '<routes>\n'
    '    <vType id="car" vClass="passenger" sigma="0"/>\n'
    '    <vType id="busType" vClass="bus" sigma="0"/>\n'
)

SCENARIOS = [
    (
        "conflicting_preemption",
        COMMON_HEADER
        + '    <flow id="ew" type="car" from="EC" to="CW" begin="0" end="120" vehsPerHour="900"/>\n'
        + '    <flow id="we" type="car" from="WC" to="CE" begin="0" end="120" vehsPerHour="900"/>\n'
        + '    <trip id="bus_SC" type="busType" from="SC" to="CN" depart="15"/>\n'
        + '</routes>\n',
        ("base", "default"),
    ),
    (
        "green_extension",
        COMMON_HEADER
        + '    <flow id="ns" type="car" from="NC" to="CS" begin="0" end="20" vehsPerHour="1200"/>\n'
        + '    <flow id="ew" type="car" from="EC" to="CW" begin="0" end="120" vehsPerHour="900"/>\n'
        + '    <trip id="bus_SC" type="busType" from="SC" to="CN" depart="32"/>\n'
        + '</routes>\n',
        ("base", "default", "nextEdges"),
    ),
    (
        "protected_left_turn",
        COMMON_HEADER
        + '    <flow id="ns" type="car" from="NC" to="CS" begin="0" end="120" vehsPerHour="1200"/>\n'
        + '    <trip id="bus_SC_left" type="busType" from="SC" to="CW" depart="5"/>\n'
        + '</routes>\n',
        ("base", "default", "nextEdges"),
    ),
    (
        "simultaneous_buses_limitation",
        COMMON_HEADER
        + '    <flow id="ew" type="car" from="EC" to="CW" begin="0" end="120" vehsPerHour="600"/>\n'
        + '    <trip id="bus_SC" type="busType" from="SC" to="CN" depart="15"/>\n'
        + '    <trip id="bus_EC" type="busType" from="EC" to="CW" depart="16"/>\n'
        + '</routes>\n',
        ("base", "default"),
    ),
]


def main():
    prio_default = "prio_default.add.xml"
    prio_nextedges = "prio_nextedges.add.xml"
    generate_priority_file(prio_default)
    generate_priority_file(prio_nextedges, ["--use-next-edges", "--reuse-phases"])

    modes = {
        "base": BASE_TLS_FILE,
        "default": prio_default,
        "nextEdges": prio_nextedges,
    }

    for sc_name, rxml, mode_list in SCENARIOS:
        results = {}
        for mode in mode_list:
            buses, prio_states = run_scenario("%s_%s" % (sc_name, mode), rxml, modes[mode])
            results[mode] = buses
            bus_summary = " ".join(
                "%s(wait=%.1f,loss=%.1f)" % (bid, buses[bid][0], buses[bid][1])
                for bid in sorted(buses.keys())
            )
            print("%s [%s]: %s prio_events=%s" % (
                sc_name, mode, bus_summary, ",".join(prio_states[:6]) if prio_states else "none"
            ))

        if sc_name == "conflicting_preemption":
            assert results["default"]["bus_SC"][1] < results["base"]["bus_SC"][1]
        elif sc_name == "green_extension":
            assert results["default"]["bus_SC"][0] < results["base"]["bus_SC"][0]
            assert results["nextEdges"]["bus_SC"][0] < results["base"]["bus_SC"][0]
        elif sc_name == "protected_left_turn":
            assert results["default"]["bus_SC_left"][0] < results["base"]["bus_SC_left"][0]
            assert results["nextEdges"]["bus_SC_left"][0] < results["base"]["bus_SC_left"][0]


if __name__ == "__main__":
    main()
