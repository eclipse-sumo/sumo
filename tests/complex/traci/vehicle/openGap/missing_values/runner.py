#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License, v. 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa
from traci.constants import INVALID_DOUBLE_VALUE  # noqa


def record_gap(target_time_headway, duration, max_decel, deactivate=None):
    traci.start([sumolib.checkBinary(sys.argv[1]), "-c", "sumo.sumocfg"])
    try:
        traci.simulationStep()
        traci.vehicle.changeLane("follower", 0, 500)
        traci.simulationStep(25)
        traci.vehicle.openGap("follower", target_time_headway, 35, duration, 0.2, max_decel)
        gaps = []
        for step in range(26, 61):
            traci.simulationStep()
            leader_id, gap = traci.vehicle.getLeader("follower", 500)
            assert leader_id == "leader"
            gaps.append(gap)
            if step == 34 and deactivate is not None:
                deactivate("follower")
        return gaps
    finally:
        traci.close()


def deactivate_with_missing_values(veh_id):
    traci.vehicle.openGap(veh_id, *([INVALID_DOUBLE_VALUE] * 5))


legacy = record_gap(-1, -1, -1)
standard = record_gap(INVALID_DOUBLE_VALUE, INVALID_DOUBLE_VALUE, INVALID_DOUBLE_VALUE)
long_duration = record_gap(-1, 600, -1)
assert legacy == standard == long_duration
print("Both forms keep the gap without a time limit.")

legacy_deactivated = record_gap(-1, -1, -1, traci.vehicle.deactivateGapControl)
standard_deactivated = record_gap(-1, -1, -1, deactivate_with_missing_values)
assert legacy_deactivated == standard_deactivated
assert legacy_deactivated != legacy
print("Both forms deactivate gap control.")
