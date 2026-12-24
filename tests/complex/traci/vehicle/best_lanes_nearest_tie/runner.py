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

import os
import sys

if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))

import sumolib  # noqa
import traci  # noqa


def offsets(vehicle):
    return tuple(lane[3] for lane in traci.vehicle.getBestLanes(vehicle))


command = [sumolib.checkBinary('sumo'), '-n', 'net.net.xml', '--no-step-log', '--no-duration-log', '--seed', '42']
traci.start(command + ['-r', 'input_routes.rou.xml', '--time-to-teleport', '30'])
try:
    traci.simulationStep(2)
    print('Route offsets', offsets('ego'))
    lane = 'approach_2'
    right = traci.lane.getChangePermissions(lane, -1)
    left = traci.lane.getChangePermissions(lane, 1)
    traci.lane.setChangePermissions(lane, ['authority'], -1)
    traci.vehicle.updateBestLanes('ego')
    blocked_right = traci.vehicle.getBestLanes('ego')[2]
    print('Right change forbidden', blocked_right[1], blocked_right[3])
    traci.lane.setChangePermissions(lane, ['authority'], 1)
    traci.vehicle.updateBestLanes('ego')
    print('Both directions forbidden', traci.vehicle.getBestLanes('ego')[2][1])
    traci.lane.setChangePermissions(lane, right, -1)
    traci.lane.setChangePermissions(lane, left, 1)
    traci.vehicle.updateBestLanes('ego')
    teleported = False
    while traci.simulation.getTime() < 62:
        traci.simulationStep()
        teleported |= 'ego' in traci.simulation.getStartingTeleportIDList()
        if 'ego' in traci.simulation.getArrivedIDList():
            print('Arrival step', traci.simulation.getTime())
            break
    print('Teleported', teleported)
finally:
    traci.close()

traci.start(command)
try:
    traci.route.add('terminal', ['approach'])
    traci.vehicle.add('ego', 'terminal', departLane='0')
    traci.simulationStep()

    for index in (2, 3):
        traci.lane.setDisallowed('approach_' + str(index), ['passenger'])
    traci.vehicle.updateBestLanes('ego')
    print('Nearest lane to the right', offsets('ego'))

    traci.lane.setDisallowed('approach_1', ['passenger'])
    traci.lane.setDisallowed('approach_3', [])
    traci.vehicle.updateBestLanes('ego')
    print('Nearest lane to the left', offsets('ego'))

    traci.lane.setDisallowed('approach_3', ['passenger'])
    traci.vehicle.updateBestLanes('ego')
    print('Equal-distance tie', offsets('ego'))
finally:
    traci.close()
