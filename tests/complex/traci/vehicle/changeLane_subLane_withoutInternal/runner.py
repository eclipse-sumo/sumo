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
# @date    2026-12-03

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa
import traci.constants as tc  # noqa


def check_lane_change(origin, lane_index, signal_index, stop_pos):
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml",
                 "-r", "input_routes.rou.xml",
                 "--lateral-resolution", "0.4", "--step-length", "0.2",
                 "--no-step-log"] + sys.argv[1:])
    signal = "r" * len(traci.trafficlight.getRedYellowGreenState("0"))
    traci.trafficlight.setRedYellowGreenState("0", signal[:signal_index] + "G" + signal[signal_index + 1:])

    traci.route.add("egoRoute", ["1si", "2o"])
    traci.vehicle.add("ego", "egoRoute", typeID="egoType", departLane="0",
                      departPos=str(traci.lane.getLength("1si_0") - 0.1))
    traci.simulationStep()
    traci.vehicle.setSpeed("ego", 0)
    traci.vehicle.setLaneChangeMode("ego", 512)

    traci.route.add("blockRoute", [origin, "2o"])
    traci.vehicle.add("block", "blockRoute", typeID="blockType", departLane=str(lane_index),
                      departPos=str(traci.lane.getLength("%s_%s" % (origin, lane_index)) - 0.1))
    traci.vehicle.setStop("block", "2o", pos=stop_pos, duration=100)
    traci.simulationStep(3)
    assert traci.vehicle.getLaneID("block") == "2o_0"
    print("%s gap %.2f" % (origin, dict(traci.vehicle.getNeighbors("ego", 2))["block"]))

    traci.vehicle.changeLane("ego", 1, 6)
    traci.simulationStep()
    _, state = traci.vehicle.getLaneChangeState("ego", 1)
    print("%s overlapping %s" % (origin, bool(state & tc.LCA_OVERLAPPING)))
    traci.simulationStep(7)
    print("%s ego lane %s" % (origin, traci.vehicle.getLaneID("ego")))
    traci.close()


# A vehicle on a different approach clears the junction before it reaches 2o.
check_lane_change("3si", 0, 8, 5.8)
# A vehicle from the target lane still occupies that lane with its rear.
check_lane_change("1si", 1, 13, 3)
