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
# @date    2026-12-25

# collisions of remote-controlled vehicles with the default collision.action 'teleport' (#6327)

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import traci  # noqa
import sumolib  # noqa

args = ["-n", "input_net2.net.xml", "--no-step-log"] + sys.argv[1:]


def add(vehID, pos):
    traci.vehicle.add(vehID, "r0", departPos=str(pos))
    traci.vehicle.setSpeed(vehID, 0)
    traci.vehicle.setLaneChangeMode(vehID, 0)


def step(steps=1):
    for _ in range(steps):
        traci.simulationStep()
        colliding = traci.simulation.getCollidingVehiclesIDList()
        teleporting = traci.simulation.getStartingTeleportIDList()
        if colliding or teleporting:
            print("time", traci.simulation.getTime(), "colliding", sorted(colliding), "teleporting", teleporting)


def printStats():
    for key in ("stats.safety.collisions", "stats.teleports.total"):
        print(key, traci.simulation.getParameter("", key))
    sys.stdout.flush()


def moveOnto(vehID, target, offset):
    x, y = traci.vehicle.getPosition(target)
    traci.vehicle.moveToXY(vehID, "", -1, x, y - offset)
    step()
    traci.vehicle.setPreviousSpeed(vehID, 0)


traci.start([sumolib.checkBinary("sumo")] + args)
# the remote-controlled vehicle stays on top of the standing victim until the remote control expires
traci.route.add("r0", ["SC", "CN"])
add("victim", 80)
add("collider", 10)
step()
moveOnto("collider", "victim", 3)
step(12)
printStats()

# the follower collides with a remote-controlled leader and with another leader further ahead
traci.load(args + ["--lateral-resolution", "0.8"])
traci.route.add("r0", ["SC", "CN"])
add("follower", 60)
add("leader", 90)
add("remote", 10)
step()
moveOnto("remote", "follower", -1)
traci.vehicle.moveTo("leader", "SC_0", 62)
step()
printStats()
traci.close()
