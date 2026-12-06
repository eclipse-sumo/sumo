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
# @date    2026-12-04

import os
import sys
from pathlib import Path

if os.environ.get("SUMO_HOME"):
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

VEHICLES = {"major", "minor"}
SUMO = [
    sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "--step-length", "0.2",
    "--no-step-log", "--duration-log.disable", "--collision.check-junctions", "--seed", "42",
] + [a for a in sys.argv[1:] if not a.startswith("--meso")]


def signal_state(major, minor):
    return "rrrrrr" + major + "rrrrrrrrrrr" + minor + "r"


def set_signals(major, minor):
    traci.trafficlight.setRedYellowGreenState("C", signal_state(major, minor))


def stage_vehicles():
    traci.vehicletype.setImperfection("DEFAULT_VEHTYPE", 0)
    traci.vehicletype.setSpeedDeviation("DEFAULT_VEHTYPE", 0)
    traci.route.add("major", ["EC", "CW"])
    traci.route.add("minor", ["WC", "CN"])
    traci.vehicle.add("major", "major", departLane="0", departPos="5", departSpeed="0")
    traci.vehicle.add("minor", "minor", departLane="1", departPos="5", departSpeed="0")
    traci.simulationStep()
    assert set(traci.vehicle.getIDList()) == VEHICLES

    # Stage the minor approach first so entry order differs from green priority.
    traci.vehicle.moveTo("minor", ":C_18_0", 2)
    traci.vehicle.setSpeed("minor", 0)
    traci.simulationStep()
    traci.vehicle.moveTo("major", ":C_6_0", 1)
    traci.vehicle.setPreviousSpeed("major", 3, 0)
    traci.vehicle.setSpeed("minor", -1)
    traci.vehicle.setPreviousSpeed("minor", 7, 0)
    assert traci.vehicle.getLaneID("major") == ":C_6_0"
    assert traci.vehicle.getLaneID("minor") == ":C_18_0"


def major_brakes_hard():
    normal_decel = traci.vehicletype.getDecel("DEFAULT_VEHTYPE")
    accelerations = []
    for _ in range(9):
        traci.simulationStep()
        assert not traci.simulation.getCollidingVehiclesIDList()
        assert set(traci.vehicle.getIDList()) == VEHICLES
        accelerations.append(traci.vehicle.getAcceleration("major"))
    return min(accelerations) < -normal_decel - 1e-6


def brakes_hard(previous, yellow, intervening_red=False):
    traci.start(SUMO)
    try:
        set_signals(*previous)
        stage_vehicles()
        if intervening_red:
            set_signals("r", "r")
        set_signals(*yellow)
        return major_brakes_hard()
    finally:
        traci.close()


def verify_checkpoint_case(options, green_phase, yellow_phase, state_file, expect_attr):
    traci.start(options)
    try:
        traci.trafficlight.setProgram("C", "clearance")
        traci.trafficlight.setPhase("C", green_phase)
        stage_vehicles()
        traci.trafficlight.setPhase("C", yellow_phase)
        traci.simulation.saveState(state_file)
        saved_xml = Path(state_file).read_text(encoding="utf-8")
        assert ('yellowFrom="' + signal_state("G", "g") + '"' in saved_xml) == expect_attr
        assert not major_brakes_hard(), "The major movement must clear without a reload"
        traci.trafficlight.setPhase("C", 2)
        traci.simulation.loadState(state_file)
        assert not major_brakes_hard(), "A quick reload must restore the priority"
    finally:
        traci.close()

    traci.start(options + ["--load-state", state_file])
    try:
        assert not major_brakes_hard(), "Loading at startup must restore the priority"
    finally:
        traci.close()


def check_checkpoint():
    options = SUMO + ["-a", "input_additional.add.xml", "--save-state.precision", "15"]
    verify_checkpoint_case(options, 3, 1, "clearance-jump-state.xml", expect_attr=True)
    verify_checkpoint_case(options, 3, 4, "clearance-seq-state.xml", expect_attr=False)


assert not brakes_hard("gG", "Yy"), "Explicit yellow priority must take precedence over green history"
assert brakes_hard("gg", "yy"), "Equal green priority must retain the existing fallback"
assert brakes_hard("Gg", "yy", intervening_red=True), "An intervening red must end green priority"
assert not brakes_hard("Gg", "yy"), "The previous major green should retain priority during yellow clearance"
print("Yellow clearance uses the preceding green priority")
check_checkpoint()
print("Quick and fresh checkpoint loads retain yellow clearance priority")
