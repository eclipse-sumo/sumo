#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://eclipse.dev/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    runner.py
# @author  Josh
# @date    2026-12-14

from __future__ import absolute_import
from __future__ import print_function

import os
import subprocess
import sys
import threading

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa
import traci.constants as tc  # noqa

DELTA_T = 1000
TIMEOUT = 6.0
sumoOptions = [a for a in sys.argv[1:] if a.startswith("--")]
positionalArgs = [a for a in sys.argv[1:] if not a.startswith("--")]
sumoBinary = sumolib.checkBinary(positionalArgs[0])


def writeConfig():
    with open("sumo.sumocfg") as fdi, open("used.sumocfg", "w") as fdo:
        fdo.write(fdi.read() % {"end": 100, "steplength": DELTA_T / 1000.})


def runClient(port, order, actions, results, stopEvent):
    events = []
    conn = None
    try:
        conn = traci.connect(port, waitBetweenRetries=0.1)
        conn.setOrder(order)
        for action in actions:
            kind = action[0]
            if kind == "step":
                conn.simulationStep(action[1])
                events.append(conn.simulation.getTime())
            elif kind == "subscribeTime":
                conn.simulation.subscribe([tc.VAR_TIME])
            elif kind == "load":
                conn.load(action[1])
                events.append(("after_load", conn.simulation.getTime()))
            elif kind == "saveState":
                conn.simulation.saveState(action[1])
            elif kind == "loadState":
                conn.simulation.loadState(action[1])
                events.append(("after_loadState", conn.simulation.getTime()))
        conn.close()
        results[order] = events
    except Exception as exc:
        if not stopEvent.is_set():
            results[order] = ("ERROR", type(exc).__name__, str(exc))
    finally:
        if conn is not None and conn._socket is not None:
            try:
                conn._socket.close()
            except Exception:
                pass


def runScenario(name, clientSpecs):
    print("=== %s ===" % name)
    sys.stdout.flush()
    writeConfig()
    port = sumolib.miscutils.getFreeSocketPort()
    sumoProcess = subprocess.Popen(
        [sumoBinary, "--num-clients", str(len(clientSpecs)),
         "-c", "used.sumocfg", "-S", "-Q", "--remote-port", str(port)] + sumoOptions,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    results = {}
    stopEvent = threading.Event()
    threads = [
        threading.Thread(target=runClient, args=(port, order, actions, results, stopEvent), daemon=True)
        for order, actions in clientSpecs
    ]
    for thread in threads:
        thread.start()
    timedOut = False
    for thread in threads:
        thread.join(TIMEOUT)
        if thread.is_alive():
            timedOut = True
            break
    if timedOut:
        stopEvent.set()
        sumoProcess.kill()
        for thread in threads:
            thread.join(2.0)
        sumoProcess.wait()
        print("TIMED OUT")
    else:
        sumoProcess.wait(timeout=TIMEOUT)
        for order, _ in sorted(clientSpecs):
            print("order %s: %s" % (order, results.get(order)))
    sys.stdout.flush()


if __name__ == "__main__":
    step = ("step", 0.0)
    runScenario(
        "load from higher-order client",
        [
            (0, [("subscribeTime",)] + [step] * 6),
            (1, [step] * 3 + [("load", ["-c", "used.sumocfg"])] + [step] * 3),
        ],
    )
    runScenario(
        "load from lower-order client",
        [
            (0, [step] * 3 + [("load", ["-c", "used.sumocfg"])] + [step] * 3),
            (1, [step] * 6),
        ],
    )
    runScenario(
        "load from middle of 3 clients with new begin and step-length",
        [
            (0, [step] * 5),
            (1, [step] * 2 + [("load", ["-c", "used.sumocfg", "--begin", "10", "--step-length", "0.5"])] + [step] * 3),
            (2, [step] * 5),
        ],
    )
    runScenario(
        "loadState from higher-order client",
        [
            (0, [step] * 6),
            (1, [step, ("saveState", "saved_state.xml"), step, step, ("loadState", "saved_state.xml")] + [step] * 3),
        ],
    )
    runScenario(
        "load while higher-order client waits for multi-step targetTime",
        [
            (0, [step] * 2 + [("load", ["-c", "used.sumocfg"])] + [step] * 2),
            (1, [("step", 5.0), step]),
        ],
    )
