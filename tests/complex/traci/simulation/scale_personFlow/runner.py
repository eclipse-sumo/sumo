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
# @date    2026-12-26

# change the demand scale while personFlows and containerFlows are running
from __future__ import print_function
from __future__ import absolute_import
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa
import sumolib  # noqa


def run(scale, changes, reload=None, routes="input_routes.rou.xml,input_routes2.rou.xml"):
    print("--scale %s, changes (time: scale) %s, reload %s" % (scale, sorted(changes.items()), reload))
    traci.start([sumolib.checkBinary('sumo'), "-n", "input_net.net.xml", "-r", routes,
                 "-a", "input_additional.add.xml",
                 "--scale", str(scale), "--no-step-log", "--tripinfo-output", "tripinfo.xml",
                 "--tripinfo-output.write-unfinished", "--save-state.transportables",
                 "--route-steps", "20"] + sys.argv[1:])
    while traci.simulation.getTime() < 70:
        if traci.simulation.getTime() in changes:
            traci.simulation.setScale(changes[traci.simulation.getTime()])
        traci.simulationStep()
        if traci.simulation.getTime() == reload:
            traci.simulation.saveState("state.xml")
            traci.simulation.loadState("state.xml")
    if reload is not None:
        print("persons at the stop:", traci.busstop.getPersonCount("bs"))
    traci.close()
    persons = {info.id: info.speedFactor for info in sumolib.xml.parse("tripinfo.xml", "personinfo")}
    departed = [(float(info.depart), info.name, info.id)
                for info in sumolib.xml.parse("tripinfo.xml", ("tripinfo", "personinfo", "containerinfo"))]
    os.remove("tripinfo.xml")
    if reload is not None:
        os.remove("state.xml")
        print("copies with the speedFactor of the first copy:",
              sorted([p for p in persons if p.count(".") == 2 and persons[p] == persons[p.rsplit(".", 1)[0]]]))
    for depart, kind, objID in sorted(departed):
        print(kind, objID, depart)
    sys.stdout.flush()


run(1, {20: 0, 40: 2})
run(0, {20: 1})
run(0.5, {20: 2, 40: 0.5})
# containers cannot be loaded from a state file yet (attribute speedFactor is not part of the schema)
# and loading this state crashes in mesosim
if "--mesosim" not in sys.argv:
    run(1, {20: 2, 40: 0}, reload=30, routes="input_routes.rou.xml")
    # loading the state adds the pending persons to the stop where they start
    run(1, {32: 0}, reload=30, routes="input_additional2.add.xml")
    run(1, {20: 0, 40: 1}, reload=30, routes="input_routes.rou.xml")
    # flows q and r are read again after loading the state which already contains q.0, q.2 and r.1
    run(0.5, {32: 1}, reload=30, routes="input_flows.flows.xml,input_routes3.rou.xml")
