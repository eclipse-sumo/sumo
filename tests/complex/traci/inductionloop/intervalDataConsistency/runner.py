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


import math
import os
import sys
import xml.etree.ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

if "--mesosim" in sys.argv:
    sys.exit()

expected_observations = {"short": {22: ("whole",), 25: ("split",), 26: ("split",)},
                         "long": {22: ("whole",), 26: ("split",)}}
expected_occupancies = {"short": {22: 30., 25: 10., 26: 20.}, "long": {22: 7.5, 26: 7.5}}
expected_partial_occupancies = {21: 0., 24: 0., 25: 10. / 3.}


def last_interval(detector):
    return (traci.inductionloop.getLastIntervalVehicleNumber(detector),
            traci.inductionloop.getLastIntervalMeanSpeed(detector),
            traci.inductionloop.getLastIntervalOccupancy(detector),
            tuple(traci.inductionloop.getLastIntervalVehicleIDs(detector)))


traci.start([sumolib.checkBinary("sumo"), "--net-file", "input_net.net.xml",
             "--route-files", "input_routes.rou.xml", "--additional-files", "input_additional.add.xml",
             "--begin", "10", "--no-step-log", "--no-duration-log"] + sys.argv[1:])

samples = {}
partial_occupancies = {}
try:
    for _ in range(20):
        begin = traci.simulation.getTime()
        if begin in expected_partial_occupancies:
            before = traci.inductionloop.getIntervalOccupancy("long")
            traci.simulation.executeMove()
            assert traci.simulation.getTime() == begin, begin
            partial_occupancies[begin] = (before, traci.inductionloop.getIntervalOccupancy("long"))
        traci.simulationStep()
        end = traci.simulation.getTime()
        current = ("split",) if end == 25 else ()
        current_ids = tuple(traci.inductionloop.getIntervalVehicleIDs("short"))
        assert current_ids == current, (end, current_ids, current)
        assert traci.inductionloop.getIntervalVehicleNumber("short") == len(current), end
        assert tuple(traci.inductionloop.getIntervalVehicleIDs("silent")) == current, end
        assert traci.inductionloop.getIntervalOccupancy("short") == 0, end
        short = last_interval("short")
        silent = last_interval("silent")
        assert short == silent, (end, short, silent)
        samples[end, "short"] = short
        samples[end, "long"] = last_interval("long")
finally:
    traci.close()

for time, expected in expected_partial_occupancies.items():
    occupancies = partial_occupancies[time]
    assert all(math.isclose(value, expected, abs_tol=0.0051) for value in occupancies), (time, occupancies, expected)

checked = 0
for interval in ET.parse("intervals.xml").getroot().iter("interval"):
    end = float(interval.get("end"))
    det = interval.get("id")
    number, speed, occupancy, vehicles = samples[end, det]
    expected = expected_observations[det].get(end, ())
    assert number == len(expected) and vehicles == expected, (det, end, number, vehicles)
    assert math.isclose(speed, 10. if expected else -1., abs_tol=0.0051), (det, end, speed)
    assert math.isclose(occupancy, float(interval.get("occupancy")), abs_tol=0.0051), (
        det, end, occupancy, interval.attrib)
    assert math.isclose(occupancy, expected_occupancies[det].get(end, 0.), abs_tol=0.0051), (det, end, occupancy)
    checked += 1
assert checked == 25, checked
print("Checked %s intervals, a complete crossing and a crossing spanning two intervals" % checked)
print("Checked occupancy before and after moving vehicles in %s steps" % len(partial_occupancies))
