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
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def check_group(domain, object_id, ids):
    count = domain.getLastStepPedestrianNumber(object_id)
    speed = domain.getLastStepPedestrianMeanSpeed(object_id)
    expected = sum(traci.person.getSpeed(p) for p in ids) / len(ids) if ids else -1
    assert count == len(ids), (object_id, count, ids)
    assert abs(speed - expected) < 1e-8, (object_id, speed, expected)


walkers = ["slow", "fast", "fast2"]
for model in ("striping", "nonInteracting"):
    traci.start(
        [
            sumolib.checkBinary("sumo"),
            "-n",
            "input_net2.net.xml",
            "-r",
            "input_routes.rou.xml",
            "--pedestrian.model",
            model,
            "--pedestrian.striping.dawdling",
            "0",
            "--no-step-log",
            "--no-warnings",
        ]
        + sys.argv[1:]
    )
    try:
        traci.simulationStep()
        traci.vehicle.setSpeed("car", 0)
        if model == "striping":
            traci.person.moveTo("fast2", "EC_1", 55)
        for _ in range(3):
            traci.simulationStep()
        assert "waiting" in traci.edge.getLastStepPersonIDs("EC")
        assert "car" in traci.edge.getLastStepVehicleIDs("EC")
        check_group(traci.edge, "EC", walkers)
        check_group(traci.edge, "WC", [])
        for lane in ("EC_0", "EC_1"):
            ids = [p for p in walkers if (traci.person.getLaneID(p) or "EC_0") == lane]
            check_group(traci.lane, lane, ids)
        if model == "striping":
            assert traci.lane.getLastStepPedestrianNumber("EC_1") == 1
        variables = (traci.constants.LAST_STEP_PEDESTRIAN_NUMBER, traci.constants.LAST_STEP_PEDESTRIAN_MEAN_SPEED)
        traci.edge.subscribe("EC", variables)
        traci.lane.subscribe("EC_0", variables)
        traci.simulationStep()
        for domain, object_id in ((traci.edge, "EC"), (traci.lane, "EC_0")):
            result = domain.getSubscriptionResults(object_id)
            assert result[variables[0]] == domain.getLastStepPedestrianNumber(object_id)
            assert result[variables[1]] == domain.getLastStepPedestrianMeanSpeed(object_id)
        print(model, "pedestrian counts, mean speeds and subscriptions matched")
    finally:
        traci.close()
