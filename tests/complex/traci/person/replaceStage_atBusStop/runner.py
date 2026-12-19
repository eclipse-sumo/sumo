#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys

sys.path.insert(0, os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa
import traci.constants as tc  # noqa


def replace_ride(person):
    stage = traci.person.getStage(person)
    assert stage.type == tc.STAGE_DRIVING and stage.line == "first"
    stage.line = "second"
    traci.person.replaceStage(person, 0, stage)
    replacement = traci.person.getStage(person)
    assert replacement.line == "second" and replacement.destStop == stage.destStop
    assert traci.person.getVehicle(person) == ""


def check_waiting_rider():
    traci.simulationStep(2)
    position = traci.person.getPosition("waiter")
    assert traci.person.getRoadID("waiter") == "SC"
    assert "waiter" in traci.busstop.getPersonIDs("origin")
    replace_ride("waiter")
    assert traci.person.getRoadID("waiter") == "SC"
    assert traci.person.getPosition("waiter") == position
    assert "waiter" in traci.busstop.getPersonIDs("origin")
    assert "waiter" not in traci.busstop.getPersonIDs("middle")
    print("Waiting rider stays at the origin stop")


def check_transfer():
    for _ in range(60):
        traci.simulationStep()
        if (traci.person.getVehicle("rider") == "firstBus"
                and traci.vehicle.getRoadID("firstBus") == "CN"
                and traci.vehicle.getSpeed("firstBus") == 0):
            break
    else:
        raise AssertionError("The rider did not reach the intermediate stop")

    replace_ride("rider")
    assert traci.person.getRoadID("rider") == "CN"
    assert "rider" not in traci.vehicle.getPersonIDList("firstBus")
    assert "rider" not in traci.busstop.getPersonIDs("onward")
    assert "rider" in traci.busstop.getPersonIDs("middle")
    assert (traci.busstop.getStartPos("middle") <= traci.person.getLanePosition("rider")
            <= traci.busstop.getEndPos("middle"))
    prior = traci.person.getStage("rider", -1)
    assert prior.destStop == "middle" and prior.length > 0 and prior.travelTime > 0

    traci.person.appendWaitingStage("rider", 5, "transferred")
    for _ in range(100):
        traci.simulationStep()
        if traci.person.getStage("rider").type == tc.STAGE_WAITING:
            completed = traci.person.getStage("rider", -1)
            assert traci.person.getRoadID("rider") == "NC"
            assert completed.vType == "bus" and completed.line == "second"
            assert "rider" not in traci.busstop.getPersonIDs("middle")
            print("Onboard rider transfers at the reached stop")
            return
    raise AssertionError("The rider did not complete the second ride")


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml",
             "-a", "input_additional.add.xml", "-r", "input_routes.rou.xml",
             "--no-step-log", "--no-duration-log"] + sys.argv[1:])
try:
    check_waiting_rider()
    check_transfer()
finally:
    traci.close()
