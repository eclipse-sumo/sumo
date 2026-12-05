#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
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
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa: E402
import traci  # noqa: E402
from traci import constants as tc  # noqa: E402


def run_client(order, port, process):
    client = traci.connect(port=port, proc=process)
    try:
        client.setOrder(order)
        veh = client.vehicle
        if order == 1:
            client.route.add("route", ["WC", "CE"])
            client.vehicletype.copy("DEFAULT_VEHTYPE", "transit")
            client.vehicletype.setVehicleClass("transit", "bus")
            for ref, pos, kind in (
                ("ego", "5", "DEFAULT_VEHTYPE"),
                ("peer", "35", "DEFAULT_VEHTYPE"),
                ("bus", "65", "transit"),
            ):
                veh.add(ref, "route", typeID=kind, departPos=pos)
        client.simulationStep()
        own, other = ("ego", "peer") if order == 1 else ("peer", "ego")
        veh.subscribeContext(own, tc.CMD_GET_VEHICLE_VARIABLE, 200, [tc.VAR_ROAD_ID])
        client.simulationStep()
        baseline = set(veh.getContextSubscriptionResults(other))
        if client.simulation.getOption("mesosim").lower() not in ("true", "1"):
            assert baseline == {"ego", "peer", "bus"}, baseline
        # The second client subscribed last. Each filter still belongs to its own reference.
        veh.addSubscriptionFilterVClass(["bus" if order == 1 else "passenger"])
        immediate = (set(veh.getContextSubscriptionResults(own)), set(veh.getContextSubscriptionResults(other)))
        client.simulationStep()
        return (
            baseline,
            immediate,
            set(veh.getContextSubscriptionResults("ego")),
            set(veh.getContextSubscriptionResults("peer")),
        )
    finally:
        client.close(wait=False)


port = sumolib.miscutils.getFreeSocketPort()
command = [
    sumolib.checkBinary("sumo"),
    "-n",
    "input_net2.net.xml",
    "--remote-port",
    str(port),
    "--num-clients",
    "2",
    "--no-step-log",
]
command.extend(sys.argv[1:])
with subprocess.Popen(command) as process, ThreadPoolExecutor(max_workers=2) as pool:
    futures = [pool.submit(run_client, order, port, process) for order in (1, 2)]
    try:
        results = [future.result(timeout=60) for future in futures]
        if process.wait(timeout=10) != 0:
            raise RuntimeError("SUMO failed after the clients disconnected")
    finally:
        if process.poll() is None:
            process.terminate()
for baseline, immediate, ego, peer in results:
    assert immediate == (set(), baseline), immediate
    assert ego == baseline & {"bus"} and peer == baseline & {"ego", "peer"}, (ego, peer)
print("Each client filtered its own reference vehicle.")
