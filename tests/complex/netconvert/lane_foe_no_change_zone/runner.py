#!/usr/bin/env python
# -*- coding: utf-8 -*-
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
# @author  Mark Colley
# @date    2026-12-02

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


def build_network(name, options):
    out = name + ".net.xml"
    subprocess.check_call([
        sumolib.checkBinary("netconvert"), "-n", "input_nodes.nod.xml",
        "-e", "input_edges.edg.xml", "-x", "input_connections.con.xml",
        "-o", out, "--no-turnarounds", "--no-warnings", *options,
    ], stdout=subprocess.DEVNULL)
    return out


def protected_edges(path):
    return [(edge.get("id"), float(param.get("value")))
            for edge in ET.parse(path).findall("edge")
            for param in edge.findall("param[@key='laneChange.prohibitNearJunction']")]


def run(name, net, change_step, expected_lane, extra=(), action_step=None, with_minor=True, expected_exit=None):
    traci.start([
        sumolib.checkBinary("sumo"), "-n", net, "-r", "input_routes.rou.xml",
        "--step-length", "0.2", "--no-step-log", "--no-warnings",
        "--collision.action", "warn", "--time-to-teleport", "-1", *extra,
    ])
    arrivals = set()
    first_exit_lane = None
    expected_arrivals = {"main", "minor"} if with_minor else {"main"}
    last_main_lane = None
    last_action_time = None
    try:
        traci.vehicle.add("main", "mainRoute", "car", departLane="1", departPos="100", departSpeed="13.9")
        if with_minor:
            traci.vehicle.add("minor", "rampRoute", "car", departLane="0", departPos="85", departSpeed="10")
        for step in range(1, 101):
            traci.simulationStep()
            arrivals.update(traci.simulation.getArrivedIDList())
            if step == 1 and action_step is not None:
                traci.vehicle.setActionStepLength("main", action_step, False)
            if "main" in traci.vehicle.getIDList():
                edge = traci.vehicle.getRoadID("main")
                if edge == "main":
                    last_main_lane = traci.vehicle.getLaneID("main")
                elif edge == "out" and first_exit_lane is None:
                    first_exit_lane = traci.vehicle.getLaneID("main")
            if action_step is not None and step == change_step + 1:
                assert traci.vehicle.getLastActionTime("main") == last_action_time
            if step == change_step:
                if action_step is not None:
                    last_action_time = traci.vehicle.getLastActionTime("main")
                traci.vehicle.setLaneChangeMode("main", 512)
                traci.vehicle.changeLane("main", 0, 0.2)
            assert traci.simulation.getCollidingVehiclesNumber() == 0, name
            if traci.simulation.getMinExpectedNumber() == 0:
                break
        assert arrivals == expected_arrivals, (name, sorted(arrivals))
        assert last_main_lane == expected_lane, (name, last_main_lane)
        if expected_exit is not None:
            assert first_exit_lane == expected_exit, (name, first_exit_lane)
        print(name, last_main_lane, ", ".join(sorted(arrivals)))
    finally:
        traci.close()


lane_foes = ["--check-lane-foes.all"]
restriction = ["--check-lane-foes.no-change-distance", "35.5"]
default = build_network("default", lane_foes)
unaffected = build_network("unaffected", restriction + ["--check-lane-foes.roundabout", "false"])
protected = build_network("protected", lane_foes + restriction)
assert protected_edges(default) == []
assert protected_edges(unaffected) == []
assert protected_edges(protected) == [("main", 35.5)]
fractional = build_network("fractional", lane_foes + [
    "--check-lane-foes.no-change-distance", "0.001", "--precision", "0"])
assert protected_edges(fractional) == [("main", 0.001)]
subprocess.check_call([
    sumolib.checkBinary("netconvert"), "-s", protected, "-o", "cleared.net.xml",
    "--no-warnings", "--check-lane-foes.no-change-distance", "0",
], stdout=subprocess.DEVNULL)
assert protected_edges("cleared.net.xml") == []
print("protected approaches", protected_edges(protected))
run("early", protected, 10, "main_0")
run("late", protected, 15, "main_1")
run("sublane", protected, 15, "main_1", ["--lateral-resolution", "0.8"])
run("between action steps", protected, 15, "main_1", action_step=0.4)

short_zone = build_network("short_zone", lane_foes + ["--check-lane-foes.no-change-distance", "15"])
run("already crossing", short_zone, 10, "main_1", ["--lateral-resolution", "0.8"],
    with_minor=False, expected_exit="out_0")
run("continuous", protected, 15, "main_1", ["--lanechange.duration", "1"])
