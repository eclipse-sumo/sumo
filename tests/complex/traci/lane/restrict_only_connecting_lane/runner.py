#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2010-2026 German Aerospace Center (DLR) and others.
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
# @date    2026-12-17

import os
import sys

sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa
import traci  # noqa


def print_routes(label):
    for vehicle_type in ('car', 'bus'):
        for mode in (traci.constants.ROUTING_MODE_DEFAULT, traci.constants.ROUTING_MODE_AGGREGATED):
            route = traci.simulation.findRoute('start', 'end', vType=vehicle_type, routingMode=mode)
            print(label, vehicle_type, mode, ' '.join(route.edges))


traci.start([sumolib.checkBinary('sumo'), '-n', 'input_net.net.xml', '-r', 'input_routes.rou.xml',
             '--no-step-log', '--no-duration-log', '--end', '5'] + sys.argv[1:])
try:
    traci.simulationStep()
    print_routes('Before restriction')
    traci.lane.setDisallowed('start_0', ['passenger'])
    print_routes('After restriction')
    traci.lane.setDisallowed('start_0', [])
    print_routes('After reopening')
finally:
    traci.close()
