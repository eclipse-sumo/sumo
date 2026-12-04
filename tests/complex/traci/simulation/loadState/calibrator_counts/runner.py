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

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def counts():
    return traci.calibrator.getPassed("source"), traci.calibrator.getInserted("source")


net = os.path.join(os.environ["SUMO_HOME"], "tests", "sumo", "three_split.net.xml")
options = [sumolib.checkBinary("sumo"), "-n", net, "-a", "input_additional.add.xml",
           "--no-step-log", "--no-duration-log"] + sys.argv[1:]

traci.start(options)
traci.simulationStep(20)
print("before saving", counts())
traci.simulation.saveState("checkpoint.xml")
traci.simulationStep(32)
print("without reloading", counts())
traci.simulation.loadState("checkpoint.xml")
print("after in-process reload", counts())
traci.simulationStep(32)
print("continued after in-process reload", counts())
traci.close()

traci.start(options + ["--load-state", "checkpoint.xml"])
print("after startup reload", counts())
traci.simulationStep(32)
print("continued after startup reload", counts())
traci.close()


def flow_state():
    return (traci.calibrator.getBegin("source"), traci.calibrator.getEnd("source"),
            traci.calibrator.getVehsPerHour("source"), traci.calibrator.getSpeed("source"),
            counts(), traci.lane.getMaxSpeed("beg_0"))


dynamic_options = options + ["--save-state.rng", "--xml-validation", "local"]
for change, begin, end, checkpoint in (("updated", 0, 120, 40), ("appended", 120, 240, 150)):
    traci.start(dynamic_options)
    traci.simulationStep(12)
    traci.calibrator.setFlow("source", begin, end, 1800, 9, "DEFAULT_VEHTYPE", "complete")
    traci.simulationStep(checkpoint)
    expected = flow_state()
    traci.simulation.saveState("checkpoint.xml")
    traci.simulationStep(checkpoint + 12)
    continued = flow_state()
    traci.calibrator.setFlow("source", begin, end, 2400, 13, "DEFAULT_VEHTYPE", "complete")
    traci.simulation.loadState("checkpoint.xml")
    print(change, "flow restored in process", flow_state() == expected)
    traci.simulationStep(checkpoint + 12)
    print(change, "flow continued in process", flow_state() == continued)
    traci.close()

    traci.start(dynamic_options + ["--load-state", "checkpoint.xml"])
    print(change, "flow restored on startup", flow_state() == expected)
    traci.simulationStep(checkpoint + 12)
    print(change, "flow continued on startup", flow_state() == continued)
    traci.close()
