#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
# @date    2026-11-30

import contextlib
import io
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa


def reject(veh_id, route_id, message, **kwargs):
    now = traci.simulation.getTime()
    active = traci.vehicle.getIDList()
    pending = traci.simulation.getPendingVehicles()
    expected = traci.simulation.getMinExpectedNumber()
    departures = traci.simulation.getDepartedIDList()
    try:
        traci.vehicle.add(veh_id, route_id, depart="immediate", **kwargs)
    except traci.TraCIException as exc:
        assert str(exc) == message, str(exc)
    else:
        raise AssertionError("Immediate insertion unexpectedly succeeded")
    assert traci.simulation.getTime() == now
    assert traci.vehicle.getIDList() == active
    assert traci.simulation.getPendingVehicles() == pending
    assert traci.simulation.getMinExpectedNumber() == expected
    assert traci.simulation.getDepartedIDList() == departures


def run(model, options):
    with contextlib.redirect_stdout(io.StringIO()):
        traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml",
                     "-a", "input_additional.add.xml", "--no-step-log", "--no-duration-log",
                     "--default.speeddev", "0", "--max-num-vehicles", "2",
                     "--device.rerouting.with-taz", "true"] + options)
    try:
        traci.route.add("connected", ["SC", "CN"])
        traci.route.add("trip", ["SC", "NC"])
        traci.route.add("zones", ["origin-source", "destination-sink"])
        position = {"departLane": "0", "departPos": "40", "departSpeed": "0"}
        routes = traci.route.getIDList()
        types = traci.vehicletype.getIDList()
        max_speed = traci.vehicletype.getMaxSpeed("DEFAULT_VEHTYPE")
        if model == "micro":
            reject("invalid", "connected", "Invalid departLane definition for vehicle 'invalid'.", departLane="99")
        reject("invalid", "connected",
               "Departure speed for vehicle 'invalid' is too high for the departure edge 'SC'.", departSpeed="100")
        assert traci.route.getIDList() == routes
        assert traci.route.getEdges("connected") == ("SC", "CN")
        assert traci.vehicletype.getIDList() == types
        assert traci.vehicletype.getMaxSpeed("DEFAULT_VEHTYPE") == max_speed
        traci.vehicle.add("blocker", "connected", **position)
        assert "blocker" not in traci.vehicle.getIDList()
        if model != "micro":
            traci.vehicle.setStop("blocker", "SC", pos=40, startPos=39, duration=100)
        traci.simulationStep()
        assert traci.simulation.getDepartedIDList() == ("blocker",)
        if model == "micro":
            traci.vehicle.setSpeed("blocker", 0)

        reject("probe", "connected", "Could not insert vehicle 'probe' immediately.", **position)
        if model == "micro":
            reject("aborted", "stopped", "Could not insert vehicle 'aborted' immediately.",
                   departLane="0", departPos="40", departSpeed="13")
            traci.vehicle.add("aborted", "connected", **position)
            traci.simulationStep()
            assert traci.simulation.getPendingVehicles() == ("aborted",)
            traci.vehicle.remove("aborted")
        traci.simulationStep()
        assert not traci.simulation.getPendingVehicles()
        traci.vehicle.remove("blocker")
        traci.simulationStep()
        assert "probe" not in traci.vehicle.getIDList()

        now = traci.simulation.getTime()
        traci.vehicle.add("probe", "connected", depart="immediate", **position)
        assert traci.simulation.getTime() == now
        assert traci.vehicle.getIDList() == ("probe",)
        assert traci.vehicle.getDeparture("probe") == now
        assert traci.simulation.getDepartedIDList() == ("probe",)
        assert not traci.simulation.getPendingVehicles()
        traci.vehicle.add("second", "connected", depart="immediate", departLane="0", departPos="70")
        reject("limit", "connected", "Could not insert vehicle 'limit' immediately.",
               departLane="0", departPos="10")
        traci.simulationStep()
        assert not traci.simulation.getDepartedIDList()
        traci.vehicle.remove("probe")
        traci.vehicle.remove("second")
        traci.simulationStep()

        reject("unresolved", "trip", "Immediate insertion requires a resolved route for vehicle 'unresolved'.")
        reject("taz", "zones", "Immediate insertion requires a resolved route for vehicle 'taz'.")
        reject("zone-args", "connected", "Immediate insertion requires a resolved route for vehicle 'zone-args'.",
               fromTaz="origin", toTaz="destination")
        traci.vehicle.add("unresolved", "trip", depart="now", **position)
        traci.vehicle.add("taz", "zones", depart="now", departLane="0", departPos="70")
        assert not traci.vehicle.getIDList()
        traci.simulationStep()
        assert traci.vehicle.getRoute("unresolved") == ("SC", "CN", "NC")
        assert traci.vehicle.getRoute("taz") == ("SC", "CN")
        assert set(traci.vehicle.getIDList()) == {"unresolved", "taz"}
        traci.vehicle.remove("unresolved")
        traci.vehicle.remove("taz")
        traci.simulationStep()
        traci.vehicle.add("zone-args", "trip", depart="now", fromTaz="origin", toTaz="destination", **position)
        traci.simulationStep()
        assert traci.vehicle.getRoute("zone-args") == ("SC", "CN")
        if model == "micro":
            traci.simulation.executeMove()
            now = traci.simulation.getTime()
            departures = traci.simulation.getDepartedIDList()
            traci.vehicle.add("invalid", "connected", depart="immediate", departLane="0", departPos="70")
            assert traci.simulation.getTime() == now
            assert traci.vehicle.getDeparture("invalid") == now
            assert traci.simulation.getDepartedIDList() == departures + ("invalid",)
            traci.simulationStep()
            assert not traci.simulation.getDepartedIDList()
        print(model, "immediate insertion checks passed")
    finally:
        traci.close()


run("micro", [])
run("meso", ["--mesosim", "--meso-edgelength", "5"])
run("ltm", ["--mesosim", "--meso-edgelength", "5", "--meso-ltm"])
