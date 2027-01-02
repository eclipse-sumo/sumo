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
# @date    2026-12-07

from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo"), "-c", "sumo.sumocfg"] + sys.argv[1:])
try:
    traci.simulationStep()

    mgr = traci.ModifierManager()

    print("base 2fi_0=%.2f 1si_0=%.2f" % (
        traci.lane.getMaxSpeed("2fi_0"),
        traci.lane.getMaxSpeed("1si_0"),
    ))

    # Stack relative rain reduction across two lanes and overlap policeman cap + fog offset on 2fi_0
    mgr.apply("lane", "2fi_0", "maxSpeed", "rain", factor=0.8)
    mgr.apply("lane", "1si_0", "maxSpeed", "rain", factor=0.8)
    print("after rain: 2fi_0=%.3f 1si_0=%.3f" % (
        traci.lane.getMaxSpeed("2fi_0"),
        traci.lane.getMaxSpeed("1si_0"),
    ))

    mgr.apply("lane", "2fi_0", "maxSpeed", "policeman", maxVal=6.0, duration=2.0)
    print("rain+policeman: 2fi_0=%.3f active=%s" % (
        traci.lane.getMaxSpeed("2fi_0"),
        sorted(mgr.getModifiers("lane", "2fi_0", "maxSpeed").keys()),
    ))

    mgr.apply("lane", "2fi_0", "maxSpeed", "fog", offset=-2.5)
    print("rain+policeman+fog(-2.5): 2fi_0=%.3f" % traci.lane.getMaxSpeed("2fi_0"))

    # Updating an existing modifier recomputes from baseline without double-stacking
    mgr.apply("lane", "2fi_0", "maxSpeed", "fog", offset=-4.0)
    print("rain+policeman+fog(-4.0): 2fi_0=%.3f baseline=%.2f" % (
        traci.lane.getMaxSpeed("2fi_0"),
        mgr.getBaseline("lane", "2fi_0", "maxSpeed"),
    ))

    # Lane halt via maxVal=0.0 overrides minVal floor; vehicle maxSpeed clamps strictly positive
    mgr.apply("lane", "1o_0", "maxSpeed", "advisory", factor=0.2, minVal=5.0)
    mgr.apply("lane", "1o_0", "maxSpeed", "full_halt", maxVal=0.0)
    print("lane halt_over_floor=%.2f" % traci.lane.getMaxSpeed("1o_0"))
    mgr.remove("lane", "1o_0", "maxSpeed", "full_halt")
    print("lane floor_after_halt=%.2f" % traci.lane.getMaxSpeed("1o_0"))
    mgr.clearTarget("lane", "1o_0")
    print("lane restored=%.2f" % traci.lane.getMaxSpeed("1o_0"))

    veh_base = traci.vehicle.getMaxSpeed("horiz")
    mgr.apply("vehicle", "horiz", "maxSpeed", "heavy_rain", offset=-40.0)
    mgr.apply("vehicle", "horiz", "maxSpeed", "incident", offset=-30.0)
    print("horiz clamped positive=%.4f (base=%.2f)" % (traci.vehicle.getMaxSpeed("horiz"), veh_base))
    mgr.clearTarget("vehicle", "horiz")
    print("horiz restored=%.2f" % traci.vehicle.getMaxSpeed("horiz"))

    # Stack disallowed vehicle classes while preserving static baseline disallow="rail_urban"
    print("1fi_0 base disallowed=%s" % (sorted(traci.lane.getDisallowed("1fi_0")),))
    mgr.disallow("lane", "1fi_0", "flooding", ["bicycle", "motorcycle"])
    mgr.disallow("lane", "1fi_0", "weight_limit", ["truck"], duration=1.0)
    print("1fi_0 stacked disallowed=%s" % (sorted(traci.lane.getDisallowed("1fi_0")),))

    # Add short-lived vehicle with timed modifier to verify safe cleanup after removal
    traci.route.add("short_1fi", ["1fi"])
    traci.vehicle.add("tempVeh", "short_1fi")
    traci.simulationStep()
    # At t=2.0: weight_limit (duration=1.0 from t=1.0) expired; policeman (duration=2.0 from t=1.0) still active
    print("t=%.1f 2fi_0=%.3f 1fi_0_disallowed=%s" % (
        traci.simulation.getTime(),
        traci.lane.getMaxSpeed("2fi_0"),
        sorted(traci.lane.getDisallowed("1fi_0")),
    ))

    mgr.apply("vehicle", "tempVeh", "speedFactor", "distracted", factor=0.7, duration=2.0)
    print("tempVeh factor=%.2f" % traci.vehicle.getSpeedFactor("tempVeh"))
    traci.vehicle.remove("tempVeh")

    traci.simulationStep()
    # At t=3.0: policeman expired; fog and rain remain on 2fi_0
    mgr.remove("lane", "2fi_0", "maxSpeed", "fog")
    print("t=%.1f after policeman expiry + fog removal: 2fi_0=%.3f" % (
        traci.simulation.getTime(),
        traci.lane.getMaxSpeed("2fi_0"),
    ))

    # Advance past tempVeh modifier expiry after tempVeh has already left the simulation
    traci.simulationStep()
    traci.simulationStep()
    print("t=%.1f tempVeh active=%s" % (
        traci.simulation.getTime(),
        "tempVeh" in traci.vehicle.getIDList(),
    ))

    # Remove global rain event across all affected lanes and clear flooding restriction
    removed_count = mgr.removeModifier("rain")
    mgr.remove("lane", "1fi_0", "disallowed", "flooding")
    print("removed_rain=%d 2fi_0=%.2f 1si_0=%.2f 1fi_0_disallowed=%s remaining=%d" % (
        removed_count,
        traci.lane.getMaxSpeed("2fi_0"),
        traci.lane.getMaxSpeed("1si_0"),
        sorted(traci.lane.getDisallowed("1fi_0")),
        len(mgr.getModifiers()),
    ))
finally:
    traci.close()
