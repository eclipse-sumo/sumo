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
# @author  Josh
# @date    2026-12-14

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa


def report(label, vehID):
    t = traci.simulation.getTime()
    v = traci.vehicle.getSpeed(vehID)
    vOrig = traci.vehicle.getSpeedWithoutTraCI(vehID)
    print("t=%.1f %-18s veh=%-10s v=%.2f vOrig=%.2f" % (t, label, vehID, v, vOrig))


traci.start([sumolib.checkBinary("sumo"),
             "-n", "input_net2.net.xml",
             "--no-step-log",
             "--default.speeddev", "0"] + sys.argv[1:])

traci.route.add("r_sc_cn", ["SC", "CN"])
traci.route.add("r_sc_cw", ["SC", "CW"])
traci.route.add("r_nc_cs", ["NC", "CS"])
traci.route.add("r_wc_ce", ["WC", "CE"])
traci.route.add("r_ec_cw", ["EC", "CW"])

# 1. Free road: setSpeed, slowDown, setAcceleration, executeMove, setSpeed(-1)
traci.vehicle.add("v_free", "r_sc_cn", departLane="0", departPos="0", departSpeed="10")
traci.vehicle.setImperfection("v_free", 0)

# 2. Ignore speed limit (bit 6 = 64 -> speedMode 95)
traci.vehicle.add("v_limit", "r_nc_cs", departLane="0", departPos="0", departSpeed="13.89")
traci.vehicle.setImperfection("v_limit", 0)
traci.vehicle.setMaxSpeed("v_limit", 25.0)
traci.vehicle.setSpeedMode("v_limit", 95)

# 3. Ignore red light (bit 4 = 0 -> speedMode 0)
traci.vehicle.add("v_red", "r_wc_ce", departLane="0", departPos="68", departSpeed="10")
traci.vehicle.setImperfection("v_red", 0)
traci.vehicle.setSpeedMode("v_red", 0)

# 4. Ignore safe velocity behind slow leader (speedMode 0 + setSpeed)
traci.vehicle.add("v_lead", "r_ec_cw", departLane="0", departPos="40", departSpeed="5")
traci.vehicle.setImperfection("v_lead", 0)
traci.vehicle.setSpeed("v_lead", 5.0)
traci.vehicle.add("v_foll", "r_ec_cw", departLane="0", departPos="15", departSpeed="10")
traci.vehicle.setImperfection("v_foll", 0)
traci.vehicle.setSpeedMode("v_foll", 0)
traci.vehicle.setSpeed("v_foll", 12.0)

# 5. Ignore junction priority foe on minor left turn (bit 3 = 0 -> speedMode 23)
traci.vehicle.add("v_prio", "r_nc_cs", departLane="0", departPos="65", departSpeed="10")
traci.vehicle.setImperfection("v_prio", 0)
traci.vehicle.add("v_minor", "r_sc_cw", departLane="1", departPos="70", departSpeed="8")
traci.vehicle.setImperfection("v_minor", 0)
traci.vehicle.setSpeedMode("v_minor", 23)

# 6. openGap (gapControlSpeed in planMoveInternal)
traci.vehicle.add("v_glead", "r_nc_cs", departLane="1", departPos="35", departSpeed="10")
traci.vehicle.setImperfection("v_glead", 0)
traci.vehicle.setSpeed("v_glead", 10.0)
traci.vehicle.add("v_gfoll", "r_nc_cs", departLane="1", departPos="15", departSpeed="10")
traci.vehicle.setImperfection("v_gfoll", 0)

# Departure step (t=0 -> t=1)
traci.simulationStep()

# Step 1 -> 2: setSpeed(0) on free road, openGap on v_gfoll, speedMode tests active
traci.vehicle.setSpeed("v_free", 0.0)
traci.vehicle.openGap("v_gfoll", 5.0, 20.0, 10.0, 1.0, 2.0)
traci.simulationStep()
report("setSpeed(0)", "v_free")
report("ignoreSpeedLimit", "v_limit")
report("ignoreRedLight", "v_red")
report("ignoreLeader", "v_foll")
report("ignoreJunctionPrio", "v_minor")
report("openGap_step1", "v_gfoll")

# Release v_foll to normal control after testing ignoreLeader so it does not collide later
traci.vehicle.setSpeedMode("v_foll", 31)
traci.vehicle.setSpeed("v_foll", -1.0)

# Step 2 -> 3: slowDown + executeMove() before simulationStep()
traci.vehicle.slowDown("v_free", 0.0, 2.0)
traci.vehicle.setSpeed("v_red", 10.0)
traci.executeMove()
report("slowDown+execMove", "v_free")
report("ignoreRed+setSpeed", "v_red")
report("ignorePrio_step2", "v_minor")
report("openGap_step2", "v_gfoll")
traci.simulationStep()
report("slowDown_afterStep", "v_free")

# Step 3 -> 4: setAcceleration
traci.vehicle.setAcceleration("v_free", 0.5, 2.0)
traci.simulationStep()
report("setAcceleration", "v_free")

# Step 4 -> 5: release TraCI control with setSpeed(-1)
traci.vehicle.setSpeed("v_free", -1.0)
traci.simulationStep()
report("released", "v_free")

traci.close()
