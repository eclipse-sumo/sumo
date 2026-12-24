#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2020-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa
from traci import constants as tc  # noqa
from traci._simulation import Stage  # noqa


sumo_binary = sumolib.checkBinary("sumo")
# The version features line lists GUI only when FOX is enabled.
parallel = "GUI" in subprocess.check_output([sumo_binary, "--version"], text=True).splitlines()[1].split()


def routing_state(workers, random_factor):
    subprocess.run([
        sumo_binary, "-n", "net.net.xml", "-r", "input_routes.rou.xml",
        "--device.rerouting.threads", str(workers), "--seed", "42", "-e", "2",
        "--weights.random-factor", str(random_factor),
        "--no-step-log", "--save-state.times", "1", "--save-state.files", "snapshot.xml",
    ], stdout=subprocess.DEVNULL, check=True)
    state = ET.parse("snapshot.xml")
    paths = {route.get("id"): route.get("edges") for route in state.findall("route")}
    return [(vehicle.get("id"), vehicle.get("speedFactor"), paths[vehicle.get("route")])
            for vehicle in state.findall("vehicle")]


num_people = 128
with Path("input_routes.rou.xml").open("w", encoding="utf8") as routes:
    print("<routes>", file=routes)
    print('    <vType id="car" vClass="passenger" speedDev="0.15"/>', file=routes)
    for i in range(num_people):
        print(f'    <person id="p{i:03d}" depart="0">', file=routes)
        print('        <personTrip from="beg" to="end" vTypes="car"/>', file=routes)
        print("    </person>", file=routes)
    print("</routes>", file=routes)

for random_factor in (1, 1.5):
    reference = routing_state(1, random_factor)
    assert [vehicle[0] for vehicle in reference] == [f"p{i:03d}_0" for i in range(num_people)]
    for workers in ((2, 4) if parallel else (1,)):
        assert routing_state(workers, random_factor) == reference, (
            f"Person routing diverged with {workers} workers and random factor {random_factor}"
        )


def check_queued_trip(action):
    trip = '<personTrip from="beg" to="end"/>'
    if action != "erase":
        trip += '<stop lane="end_0" duration="10"/>'
    Path("queued.rou.xml").write_text(f"""
<routes>
    <person id="ready" depart="0">
        <personTrip from="beg" to="end" modes="car"/>
    </person>
    <person id="queued" depart="100">
        {trip}
    </person>
</routes>
""", encoding="utf8")
    # The number of connection attempts depends on how quickly SUMO starts.
    with redirect_stdout(StringIO()):
        traci.start([
            sumolib.checkBinary("sumo"), "-n", "net.net.xml", "-r", "queued.rou.xml",
            "--device.rerouting.threads", "4", "--seed", "42", "--no-step-log",
        ], stdout=subprocess.DEVNULL)
    try:
        traci.person.removeStage("queued", 0)
        assert traci.person.getStage("queued", 0).type == tc.STAGE_TRIP
        if action == "erase":
            # Removing this trip first materializes its walk. A second call erases it.
            traci.person.remove("queued")
            traci.person.remove("queued")
        elif action == "remove stage":
            traci.person.removeStage("queued", 0)
        elif action == "replace stage":
            traci.person.replaceStage("queued", 0, Stage(
                type=tc.STAGE_WAITING, edges=["beg"], travelTime=10, description="replacement"
            ))
        else:
            traci.person.replaceStage("queued", 0, Stage(type=tc.STAGE_TRIP, edges=["end"], line="car"))
            traci.person.removeStage("queued", 0)
            assert traci.person.getStage("queued", 0).type == tc.STAGE_TRIP

        if action in ("remove stage", "replace stage"):
            active = traci.person.getStage("queued", 0).type
            remaining = traci.person.getRemainingStages("queued")
            assert active != tc.STAGE_TRIP

        traci.simulationStep()
        assert traci.person.getStage("ready", 0).type == tc.STAGE_DRIVING
        if action == "erase":
            assert "queued" not in traci.person.getIDList()
        elif action in ("remove stage", "replace stage"):
            assert traci.person.getStage("queued", 0).type == active
            assert traci.person.getRemainingStages("queued") == remaining
        else:
            assert traci.person.getStage("queued", 0).type == tc.STAGE_DRIVING
    finally:
        traci.close()


if parallel:
    for action in ("erase", "remove stage", "replace stage", "replace with trip"):
        check_queued_trip(action)
print(f"Checked the routes, speed factors, and order of {num_people} person trips")
