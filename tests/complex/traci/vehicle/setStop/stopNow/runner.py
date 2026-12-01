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


def check_stop(across_junction):
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "--no-step-log"] + sys.argv[1:])
    try:
        traci.route.add("straight", ["SC", "CN"])
        traci.vehicletype.setSpeedFactor("DEFAULT_VEHTYPE", 1.5)
        traci.vehicletype.setSpeedDeviation("DEFAULT_VEHTYPE", 0.)
        traci.vehicle.add("ego", "straight", departLane="0", departSpeed="max")
        traci.simulationStep()

        if traci.simulation.getOption("mesosim") == "true":
            try:
                traci.vehicle.stopNow("ego", duration=3)
            except traci.TraCIException as error:
                assert "requires a microscopic vehicle on the road" in str(error)
                print("Microscopic vehicle required")
                return False
            raise AssertionError("stopNow accepted a mesoscopic vehicle")

        if across_junction:
            traci.vehicle.moveTo("ego", "SC_0", traci.lane.getLength("SC_0") - 1)
        traci.vehicle.stopNow("ego", duration=3)
        expected_lane = "CN_0" if across_junction else "SC_0"
        stop, = traci.vehicle.getStops("ego", 1)
        assert stop.lane == expected_lane, stop
        assert stop.duration == 3, stop

        for _ in range(30):
            traci.simulationStep()
            if traci.vehicle.isStopped("ego"):
                assert traci.vehicle.getLaneID("ego") == expected_lane
                print("Stopped on", expected_lane)
                return True
        raise AssertionError("Vehicle did not reach the scheduled stop")
    finally:
        traci.close()


def check_stationary_stop():
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "--no-step-log"] + sys.argv[1:])
    try:
        traci.route.add("straight", ["SC", "CN"])
        traci.vehicle.add("standing", "straight", departLane="0", departSpeed="0")
        traci.simulationStep()
        assert traci.vehicle.getSpeed("standing") == 0
        pos = traci.vehicle.getLanePosition("standing")
        traci.vehicle.setStop("standing", "SC", pos)
        explicit, = traci.vehicle.getStops("standing")
        traci.vehicle.replaceStop("standing", 0, "")

        traci.vehicle.stopNow("standing")
        automatic, = traci.vehicle.getStops("standing")
        assert automatic.lane == explicit.lane
        assert automatic.endPos == explicit.endPos == pos
        assert (automatic.duration, automatic.until) == (explicit.duration, explicit.until)
        print("Stationary stop matches explicit stop defaults")
    finally:
        traci.close()


if check_stop(False):
    check_stop(True)
    check_stationary_stop()
