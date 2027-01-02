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
import sys

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


def timings(program):
    logic = next(p for p in tls.getAllProgramLogics("C") if p.programID == program)
    return [(p.duration, p.minDur, p.maxDur) for p in logic.phases]


traci.start([sumolib.checkBinary("sumo"), "-n", "input_net2.net.xml", "-a", "input_additional.add.xml",
             "--step-length", "0.5", "--no-step-log", "--no-warnings"] + sys.argv[1:])
try:
    tls = traci.trafficlight
    tls.setProgram("C", "0")
    traci.simulationStep()
    adaptive = timings("adaptive")
    cycle = float(tls.getParameter("C", "cycleTime"))
    old = timings("0")
    tls.setPhaseDuration("C", 1.5)
    pending = tls.getNextSwitch("C")
    tls.setPhaseTotalDuration("C", 0, 4.5)
    tls.setPhaseTotalDuration("C", 1, 2.5)
    print("pending switch preserved", tls.getNextSwitch("C") == pending)
    print("fixed timings", timings("0")[:2])
    print("cycle adjusted", float(tls.getParameter("C", "cycleTime")) == cycle - old[0][0] - old[1][0] + 7)
    print("other program preserved", timings("adaptive") == adaptive)
    last_phase = tls.getPhase("C")
    entered = None
    visits = {0: [], 1: []}
    for _ in range(600):
        traci.simulationStep()
        phase = tls.getPhase("C")
        if phase != last_phase:
            now = traci.simulation.getTime()
            if entered is not None and last_phase in visits:
                visits[last_phase].append(now - entered)
            last_phase, entered = phase, now
        if len(visits[0]) >= 2 and len(visits[1]) >= 2:
            break
    print("completed visits", visits[0][:2], visits[1][:2])

    tls.setProgram("C", "adaptive")
    tls.setParameter("C", "cycleTime", "120")
    tls.setPhaseTotalDuration("C", 0, 7)
    print("actuated timing", timings("adaptive")[0])
    print("explicit cycle preserved", float(tls.getParameter("C", "cycleTime")) == 120)
    before = timings("adaptive")
    for index, value in [(-1, 5), (len(before), 5), (0, 0), (0, 0.0001), (0, float("nan")), (0, float("inf"))]:
        try:
            tls.setPhaseTotalDuration("C", index, value)
        except traci.TraCIException:
            continue
        raise AssertionError("accepted invalid phase duration or index")
    print("invalid edits preserved program", timings("adaptive") == before)
finally:
    traci.close()
