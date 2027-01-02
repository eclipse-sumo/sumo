#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-02

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa
import traci.constants as tc  # noqa


def simulate(arrival_pos):
    traci.route.add("original", ["a", "d1"])
    traci.vehicle.add("bike", "original", typeID="DEFAULT_BIKETYPE")
    traci.person.add("rider", "a", 0, depart=tc.DEPARTFLAG_TRIGGERED)
    traci.person.appendDrivingStage("rider", "d1", "bike")
    traci.person.appendWaitingStage("rider", 30, "after ride")

    for _ in range(60):
        traci.simulationStep()
        if traci.person.getVehicle("rider") == "bike" and traci.vehicle.getSpeed("bike") > 0:
            break
    else:
        raise AssertionError("The rider never boarded the moving bicycle")

    assert traci.vehicle.getRoadID("bike") == "a"
    assert traci.vehicle.getPersonIDList("bike") == ("rider",)
    ride = traci.person.getStage("rider", 0)
    assert ride.type == tc.STAGE_DRIVING and ride.edges[-1] == "d1"
    departure = ride.depart
    future_stage = repr(traci.person.getStage("rider", 1))

    traci.vehicle.setRoute("bike", ["a", "d2"])
    traci.vehicle.setStop("bike", "d2", 20, duration=4)
    ride.edges = ["d2"]
    ride.arrivalPos = arrival_pos
    traci.person.replaceStage("rider", 0, ride)

    ride = traci.person.getStage("rider", 0)
    assert traci.person.getRemainingStages("rider") == 2
    assert repr(traci.person.getStage("rider", 1)) == future_stage
    print("Ride destination", ride.edges[-1], ride.arrivalPos)
    onboard = traci.person.getVehicle("rider") == "bike"
    print("Rider remains on the bicycle", onboard)
    if not onboard:
        return

    assert ride.depart == departure
    assert traci.vehicle.getPersonIDList("bike") == ("rider",)
    traci.person.removeStage("rider", 1)
    traci.person.appendWalkingStage("rider", ["d2"], 30)
    traci.person.appendWaitingStage("rider", 30)

    for _ in range(100):
        traci.simulationStep()
        if traci.person.getVehicle("rider") == "":
            break
    else:
        raise AssertionError("The rider never alighted at the new stop")

    assert traci.vehicle.getRoadID("bike") == traci.person.getRoadID("rider") == "d2"
    assert traci.person.getStage("rider", 0).type == tc.STAGE_WALKING
    assert abs(traci.person.getLanePosition("rider") - 20) < 2
    assert traci.vehicle.getPersonIDList("bike") == ()
    print("Rider continues on foot from the new stop")


simulation_args = ["-n", "input_net.net.xml", "--no-step-log"] + sys.argv[1:]
traci.start([sumolib.checkBinary("sumo")] + simulation_args)
try:
    simulate(20)
    traci.load(simulation_args)
    simulate(float("inf"))
finally:
    traci.close()
