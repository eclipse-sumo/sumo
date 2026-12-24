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
# @date    2026-12-02

from __future__ import print_function

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def run(extend_stop):
    traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "-r", "input_routes.rou.xml",
                 "-a", "input_additional2.add.xml", "--no-step-log"] + sys.argv[1:])
    try:
        # The external controller owns battery energy transfer during the stop.
        traci.chargingstation.setChargingPower("charger", 0)
        arrived = None
        while traci.simulation.getMinExpectedNumber() > 0:
            traci.simulationStep()
            time = traci.simulation.getTime()
            parked = "ev" in traci.vehicle.getIDList() and traci.vehicle.isStoppedParking("ev")
            if parked and arrived is None:
                stop = traci.vehicle.getStops("ev", 1)[0]
                if stop.stoppingPlaceID != "charger":
                    continue
                arrived = time
                if extend_stop:
                    charge = float(traci.vehicle.getParameter("ev", "device.battery.chargeLevel"))
                    traci.vehicle.setParameter("ev", "device.battery.chargeLevel", str(charge + 10))
                    updated = float(traci.vehicle.getParameter("ev", "device.battery.chargeLevel"))
                    print("External transfer (Wh): %.2f" % (updated - charge))
                    traci.vehicle.setStopParameter("ev", 0, "duration", "8")
            if arrived is not None and not parked:
                print("Parking time (s): %.2f" % (time - arrived))
                return time - arrived
        raise RuntimeError("The vehicle did not complete its charging stop")
    finally:
        traci.close()


if __name__ == "__main__":
    if "--mesosim" in sys.argv:
        print("This example requires microscopic simulation")
        sys.exit(0)
    fixed = run(extend_stop=False)
    extended = run(extend_stop=True)
    assert extended > fixed
