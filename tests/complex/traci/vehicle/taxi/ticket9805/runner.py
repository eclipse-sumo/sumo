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
# @author  Jakob Erdmann
# @date    2026-04-23

from __future__ import absolute_import
from __future__ import print_function
import os
import sys

if os.environ.get("SUMO_HOME"):
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import sumolib  # noqa
import traci  # noqa
import traci.constants as tc  # noqa


def resolve_fixture(filename, parent_levels=0):
    if os.path.exists(filename):
        return filename
    base = os.path.dirname(os.path.abspath(__file__))
    for _ in range(parent_levels):
        base = os.path.dirname(base)
    return os.path.join(base, filename)


sumoBinary = sumolib.checkBinary("sumo")
net_file = resolve_fixture("input_net4.net.xml", parent_levels=2)
route_file = resolve_fixture("input_routes.rou.xml", parent_levels=0)

traci.start([
    sumoBinary,
    "-n", net_file,
    "-r", route_file,
    "--no-step-log",
    "--device.taxi.dispatch-algorithm", "traci",
] + sys.argv[1:])

dispatched_g2 = False
removed_g2 = False
removed_taxi2 = False
removed_taxi3 = False
removed_p2 = False
added_traci_person = False
dispatched_traci_person = False
prev_onboard = None

try:
    for step in range(300):
        traci.simulationStep()
        t = traci.simulation.getTime()
        new_res = traci.person.getTaxiReservations(1)
        if step == 0:
            by_group = {r.group: r for r in new_res}
            print("initial reservations", [(r.id, r.persons, r.arrivalPos) for r in new_res])
            traci.vehicle.dispatchTaxi("taxi_0", [by_group["p0"].id])
            traci.vehicle.dispatchTaxi("taxi_1", [by_group["g1"].id])
            traci.vehicle.dispatchTaxi("taxi_2", [by_group["p1"].id])
            traci.vehicle.dispatchTaxi("taxi_3", [by_group["p2"].id])

        # Remove taxi_3 while p2 is still ASSIGNED (not yet onboard)
        if not removed_taxi3 and t == 5.0 and "taxi_3" in traci.vehicle.getIDList():
            traci.vehicle.remove("taxi_3")
            removed_taxi3 = True
            print("t=%s after remove assigned taxi_3: new=%s" % (
                t, [(r.id, r.persons, r.state) for r in traci.person.getTaxiReservations(1)]))

        # Remove p2 after its assigned taxi was removed (must not dereference deleted taxi)
        if removed_taxi3 and not removed_p2 and t == 10.0 and "p2" in traci.person.getIDList():
            traci.person.remove("p2")
            removed_p2 = True
            print("t=%s after remove p2: all=%s" % (
                t, [(r.id, r.persons, r.state) for r in traci.person.getTaxiReservations(0)]))

        # Test TraCI appendStage arrivalPos validation and negative arrivalPos
        if not added_traci_person and t == 15.0:
            traci.person.add("p_traci", "A2B2", 10.0)
            try:
                bad_stage = traci.simulation.Stage(
                    type=tc.STAGE_DRIVING, edges=["C2D2"], line="taxi", arrivalPos=-500.0
                )
                traci.person.appendStage("p_traci", bad_stage)
                print("ERROR: bad arrivalPos accepted")
            except traci.TraCIException:
                print("t=%s rejected out-of-range arrivalPos" % t)
            good_stage = traci.simulation.Stage(
                type=tc.STAGE_DRIVING, edges=["C2D2"], line="taxi", arrivalPos=-20.0
            )
            traci.person.appendStage("p_traci", good_stage)
            added_traci_person = True

        # Remove taxi_2 as soon as p1 is onboard
        onboard = traci.person.getTaxiReservations(8)
        onboard_summary = [(r.id, r.persons, r.state) for r in onboard]
        if onboard_summary != prev_onboard:
            print("t=%s onboard=%s" % (t, onboard_summary))
            prev_onboard = onboard_summary

        if not removed_taxi2:
            for r in onboard:
                if "p1" in r.persons and "taxi_2" in traci.vehicle.getIDList():
                    traci.vehicle.remove("taxi_2")
                    removed_taxi2 = True
                    after = [(x.id, x.persons, x.state) for x in traci.person.getTaxiReservations(8)]
                    print("t=%s after remove onboard taxi_2: onboard=%s" % (t, after))
                    break

        # Dispatch g2/g3 grouped reservation once taxi_0 is empty, then remove g2 before pickup
        if not dispatched_g2 and t >= 25.0:
            g2_res = [r for r in traci.person.getTaxiReservations(3) if r.group == "g2"]
            empty = traci.vehicle.getTaxiFleet(0)
            if g2_res and empty:
                traci.vehicle.dispatchTaxi(empty[0], [g2_res[0].id])
                dispatched_g2 = True
                print("t=%s dispatched g2 to %s" % (t, empty[0]))
        elif dispatched_g2 and not removed_g2 and "g2" in traci.person.getIDList():
            traci.person.remove("g2")
            removed_g2 = True
            res_g2 = [(r.id, r.persons, r.state) for r in traci.person.getTaxiReservations(0) if r.group == "g2"]
            print("t=%s after remove g2 before pickup: g2=%s" % (t, res_g2))

        # Dispatch p_traci once a taxi is empty
        if added_traci_person and not dispatched_traci_person:
            pt_res = [r for r in traci.person.getTaxiReservations(3) if r.group == "p_traci"]
            empty = traci.vehicle.getTaxiFleet(0)
            if pt_res and empty:
                print("t=%s p_traci reservation arrivalPos=%.2f" % (t, pt_res[0].arrivalPos))
                traci.vehicle.dispatchTaxi(empty[0], [pt_res[0].id])
                dispatched_traci_person = True

        if traci.simulation.getMinExpectedNumber() == 0:
            print("t=%s finished cleanly, onboard=%s, remaining=%s" % (
                t,
                traci.person.getTaxiReservations(8),
                traci.person.getTaxiReservations(0),
            ))
            break
except traci.FatalTraCIError as e:
    print("FatalTraCIError:", e)
finally:
    try:
        traci.close()
    except Exception:
        pass
