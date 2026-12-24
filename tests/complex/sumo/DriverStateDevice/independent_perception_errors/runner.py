#!/usr/bin/env python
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


VEHICLE = "follower"
DEVICE = "device.driverstate."


def follow_speed(headway_coefficient, speed_difference_coefficient):
    traci.vehicle.setParameter(VEHICLE, DEVICE + "headwayErrorCoefficient", str(headway_coefficient))
    traci.vehicle.setParameter(VEHICLE, DEVICE + "speedDifferenceErrorCoefficient",
                               str(speed_difference_coefficient))
    return traci.vehicle.getFollowSpeed(VEHICLE, 15, 15, 10, 4.5)


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "-r", "input_routes.rou.xml",
             "--no-step-log"])

opposing_errors = False
for _ in range(40):
    traci.simulationStep()
    reference = follow_speed(0, 0)
    headway_effect = follow_speed(1, 0) - reference
    speed_difference_effect = follow_speed(0, 1) - reference
    opposing_errors = opposing_errors or headway_effect * speed_difference_effect < -1e-10
print("Headway and speed-difference errors can have opposite signs", opposing_errors)

traci.vehicle.setParameter(VEHICLE, DEVICE + "awareness", "1")
print("Both errors clear at full awareness", follow_speed(1, 1) == follow_speed(0, 0))
traci.close()
