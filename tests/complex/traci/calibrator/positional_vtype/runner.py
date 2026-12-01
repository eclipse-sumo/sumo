#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def start(additions):
    options = [
        "-n", "net.net.xml", "-r", "input_routes.rou.xml",
        "-a", "input_additional.add.xml," + additions,
        "--no-step-log", "--duration-log.disable", "--save-state.rng",
    ] + sys.argv[1:]
    traci.start([sumolib.checkBinary("sumo")] + options)
    return options


def advance(vehicle, lane, position):
    previous = None
    for _ in range(70):
        traci.simulationStep()
        if vehicle in traci.vehicle.getIDList():
            current = traci.vehicle.getLaneID(vehicle)
            if current == lane and traci.vehicle.getLanePosition(vehicle) >= position:
                return previous
            previous = current
    raise RuntimeError(f"{vehicle} did not reach {position} m on {lane}")


def check_type(vehicle, stage, expected):
    actual = traci.vehicle.getTypeID(vehicle)
    print(stage, actual)
    assert actual == expected


def check_approach_occupancy(vehicle, lane):
    front = traci.vehicle.getLanePosition(vehicle)
    expected = (50 - front) / traci.lane.getLength(lane)
    occupancy = traci.lane.getLastStepOccupancy(lane)
    assert abs(occupancy - expected) < 1e-6, (lane, occupancy, expected)
    print("Actual approach lane remains occupied")


options = start("input_additional2.add.xml")
try:
    advance("v", "middle_0", 0)
    check_type("v", "Before point", "short")
    traci.simulation.saveState("before-point.xml")
    traci.load(options + ["--load-state", "before-point.xml"])
    advance("v", "middle_0", 20)
    check_type("v", "After reload and crossing", "long")
    check_approach_occupancy("v", "beg_2")
    assert traci.lane.getLastStepOccupancy("beg_0") == 0
    assert traci.vehicle.getLanePosition("v") < 45
    traci.simulationStep()
    assert traci.vehicle.getLanePosition("v") >= 55
    check_type("v", "After both points in one step", "adjusted")
    advance("v", "middle_0", 70)
    check_type("v", "Class disallowed on current lane", "adjusted")
    advance("v", "middle_0", 300)
    check_type("v", "After edge calibrator", "short")
    advance("v", "end_0", 0)
    check_type("v", "Class disallowed on next lane", "short")
finally:
    traci.close()


for stage, target, additions in (
        ("Runtime target", "runtimeType", "input_additional3.add.xml"),
        ("Resized target", "temporary", "input_additional3.add.xml"),
        ("Resized distribution member", "temporary", "input_additional4.add.xml")):
    start(additions)
    try:
        advance("v", "middle_0", 0)
        if target == "runtimeType":
            traci.vehicletype.copy("short", target)
            traci.vehicletype.setLength(target, 50)
            traci.calibrator.setFlow("changeTarget", 0, 80, -1, -1, target, "route")
        else:
            traci.vehicletype.setLength(target, 50)
        traci.vehicle.add("next", "route", "short", departLane="1", departPos="5.1", departSpeed="max")
        advance("v", "middle_0", 20)
        check_type("v", f"{stage} with missing history", "short")
        approach = advance("next", "middle_0", 0)
        assert approach.startswith("beg_")
        advance("next", "middle_0", 20)
        check_type("next", f"{stage} with retained history", target)
        check_approach_occupancy("next", approach)
    finally:
        traci.close()
