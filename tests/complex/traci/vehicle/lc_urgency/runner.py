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


def add_pair(name, edge, kind, direction, ego_type, position):
    speed_gain = kind == tc.LCA_SPEEDGAIN
    lane = int(direction < 0)
    traci.route.add(name, [edge])
    if speed_gain:
        traci.vehicle.add(name + ".leader", name, "leader", departLane=str(lane),
                          departPos=str(position + 20), departSpeed="4")
    traci.vehicle.add(name, name, ego_type, departLane=str(lane),
                      departPos=str(position), departSpeed="5")
    traci.vehicle.add(name + ".follower", name, "speedFollower" if speed_gain else "keepFollower",
                      departLane=str(1 - lane), departPos=str(position - 7),
                      departSpeed="6" if speed_gain else "5")


def check_model(model, options):
    sumo = sumolib.checkBinary("sumo")
    traci.start([sumo, "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
                 "--step-length", "0.1", "--no-step-log", "--no-duration-log",
                 "--xml-validation", "local"] + options)
    try:
        cases = [
            ("keep", "A", tc.LCA_KEEPRIGHT, -1, "keepUrgent", 100),
            ("keepDefault", "B", tc.LCA_KEEPRIGHT, -1, "keepDefault", 100),
            ("keepHigh", "B", tc.LCA_KEEPRIGHT, -1, "keepHigh", 600),
            ("keepCancelled", "A", tc.LCA_KEEPRIGHT, -1, "keepUrgent", 600),
            ("speedLeft", "C", tc.LCA_SPEEDGAIN, 1, "speedUrgent", 100),
            ("speedLeftHigh", "D", tc.LCA_SPEEDGAIN, 1, "speedHigh", 100),
            ("speedRight", "C", tc.LCA_SPEEDGAIN, -1, "speedUrgent", 600),
            ("speedRightHigh", "D", tc.LCA_SPEEDGAIN, -1, "speedHigh", 600),
        ]
        for name, edge, kind, direction, ego_type, position in cases:
            add_pair(name, edge, kind, direction, ego_type, position)

        traci.simulationStep()
        for name, _, kind, direction, _, _ in cases:
            parameter = "keepRightProbability" if kind == tc.LCA_KEEPRIGHT else (
                "speedGainProbabilityLeft" if direction > 0 else "speedGainProbabilityRight")
            traci.vehicle.setParameter(name, "laneChangeModel." + parameter, "100")
        mode = traci.vehicle.getLaneChangeMode("keepCancelled")
        traci.vehicle.setLaneChangeMode("keepCancelled", mode & ~(3 << 6))

        requested = {case[0]: False for case in cases}
        accepted = {case[0]: False for case in cases}
        changed_lane = {case[0]: False for case in cases}
        min_follower_speed = {case[0]: float("inf") for case in cases}
        for _ in range(120):
            traci.simulationStep()
            for name, _, kind, direction, _, _ in cases:
                before, after = traci.vehicle.getLaneChangeState(name, direction)
                urgent_request = kind | tc.LCA_URGENT
                requested[name] |= before & urgent_request == urgent_request
                accepted[name] |= after & urgent_request == urgent_request
                changed_lane[name] |= traci.vehicle.getLaneIndex(name) == int(direction > 0)
                follower = traci.vehicle.getSpeed(name + ".follower")
                min_follower_speed[name] = min(min_follower_speed[name], follower)

        assert accepted["keep"] and changed_lane["keep"]
        assert accepted["speedLeft"] and changed_lane["speedLeft"]
        assert accepted["speedRight"] and changed_lane["speedRight"]
        assert requested["keepCancelled"] and not accepted["keepCancelled"] and not changed_lane["keepCancelled"]
        assert not any(accepted[name] for name in ("keepDefault", "keepHigh", "speedLeftHigh", "speedRightHigh"))
        assert min_follower_speed["keep"] + 0.25 < min_follower_speed["keepDefault"]
        assert min_follower_speed["keep"] + 0.25 < min_follower_speed["keepHigh"]
        assert min_follower_speed["keep"] + 0.25 < min_follower_speed["keepCancelled"]
        assert min_follower_speed["speedLeft"] + 0.25 < min_follower_speed["speedLeftHigh"]
        assert min_follower_speed["speedRight"] + 0.25 < min_follower_speed["speedRightHigh"]
        print(model, "urgent lane changes open a gap")
    finally:
        traci.close()


check_model("LC2013", [])
check_model("SL2015", ["--lateral-resolution", "0.8"])
