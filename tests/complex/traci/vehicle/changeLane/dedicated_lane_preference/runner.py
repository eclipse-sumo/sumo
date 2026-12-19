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

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


def run_case(lateral_resolution, initial_lane, dedicated_lane, barrier_lane, slow):
    network = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "changed_while_blocked",
                           "input_net.net.xml")
    traci.start([sumolib.checkBinary("sumo"), "-n", network, "--step-length", "0.1",
                 "--lateral-resolution", lateral_resolution, "--no-step-log", "--no-duration-log"] + sys.argv[1:])
    try:
        traci.lane.setAllowed("gneE0_%d" % dedicated_lane, ["bus"])
        if barrier_lane is not None:
            traci.lane.setChangePermissions("gneE0_%d" % barrier_lane, ["passenger"], 1)
        if slow:
            traci.lane.setMaxSpeed("gneE0_%d" % dedicated_lane, 6)

        traci.route.add("r", ["gneE0"])
        traci.vehicletype.copy("DEFAULT_VEHTYPE", "bus")
        traci.vehicletype.setVehicleClass("bus", "bus")
        traci.vehicletype.setSpeedFactor("bus", 1)
        traci.vehicletype.setMaxSpeed("bus", 13)
        traci.vehicletype.setImperfection("bus", 0)
        traci.vehicle.add("ego", "r", typeID="bus", depart="now", departLane=str(initial_lane),
                          departPos="100", departSpeed="6" if slow else "13")

        sequence = [str(initial_lane)]
        previous = initial_lane
        for _ in range(150):
            traci.simulationStep()
            lane = traci.vehicle.getLaneIndex("ego")
            if lane != previous:
                direction = 1 if lane > previous else -1
                reasons = traci.vehicle.getLaneChangeStatePretty("ego", direction)[0]
                motive = next((reason for reason in ("dedicated", "speedGain", "keepRight") if reason in reasons), "?")
                sequence.append("%s(%s)" % (lane, motive))
                previous = lane
        return " ".join(sequence)
    finally:
        traci.close()


for model, resolution in [("LC2013", "0"), ("SL2015", "0.8")]:
    for name, initial, dedicated, barrier, slow in [
        ("open", 1, 2, None, False),
        ("blocked", 1, 2, 1, False),
        ("two_lanes", 0, 2, None, False),
        ("blocked_second", 0, 2, 1, False),
        ("slower_dedicated", 0, 0, None, True),
    ]:
        print("%s %s %s" % (model, name, run_case(resolution, initial, dedicated, barrier, slow)))
