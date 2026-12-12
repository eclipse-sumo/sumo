#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa
import traci.constants as tc  # noqa


def plan(person):
    return [repr(traci.person.getStage(person, index))
            for index in range(traci.person.getRemainingStages(person))]


def check_moving(person, change):
    before = plan(person)
    try:
        change()
    except traci.TraCIException as error:
        assert "while vehicle 'bus' is moving" in str(error), error
    else:
        raise AssertionError("Accepted a moving ride edit for " + person)
    assert traci.person.getVehicle(person) == "bus"
    assert plan(person) == before


def wait_for_bus(stopped):
    for _ in range(100):
        traci.simulationStep()
        riders = ("replace", "remove", "bulk")
        if set(riders).issubset(traci.person.getIDList()) and all(traci.person.getVehicle(p) == "bus" for p in riders):
            is_stopped = traci.vehicle.getSpeed("bus") == 0
            if is_stopped == stopped and (not stopped or traci.vehicle.getRoadID("bus") == "CN"):
                return
    raise AssertionError("The riders did not reach the requested bus state")


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "-r", "input_routes.rou.xml",
             "-a", "input_additional.add.xml", "--no-step-log", "--no-duration-log"] + sys.argv[1:])
try:
    wait_for_bus(False)
    ride = traci.person.getStage("replace", 0)
    check_moving("replace", lambda: traci.person.replaceStage("replace", 0, ride))
    check_moving("remove", lambda: traci.person.removeStage("remove", 0))
    check_moving("bulk", lambda: traci.person.removeStages("bulk"))
    print("Moving ride edits preserve the passenger plans")

    future = traci.person.getStage("replace", 1)
    future.description = "future replacement"
    traci.person.replaceStage("replace", 1, future)
    traci.person.removeStage("remove", 1)
    assert traci.person.getRemainingStages("remove") == 1
    print("Future stages remain editable while riding")

    wait_for_bus(True)
    wait = traci.simulation.Stage(tc.STAGE_WAITING, edges=["CN"], travelTime=5, description="released")
    traci.person.replaceStage("replace", 0, wait)
    traci.person.removeStage("remove", 0)
    traci.person.removeStages("bulk")
    assert all(traci.person.getVehicle(person) == "" for person in ("replace", "remove", "bulk"))
    print("Stopped ride edits release the passengers")
finally:
    traci.close()
