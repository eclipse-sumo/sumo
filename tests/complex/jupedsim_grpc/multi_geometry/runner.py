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

import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import grpc
from google.protobuf.struct_pb2 import Struct

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools", "jupedsim_grpc"))
import jupedsim_pb2 as api  # noqa: E402
import jupedsim_pb2_grpc as service  # noqa: E402
from servicer import JuPedSimServiceServicer  # noqa: E402


def rectangle(x, y, width, height):
    corners = [(x, y), (x + width, y), (x + width, y + height), (x, y + height)]
    return api.Polygon(points=[api.Point(x=px, y=py) for px, py in corners])


def check_simulations(client):
    origins = (0, 100)
    geometries = [
        client.CreateGeometry(api.CreateGeometryRequest(boundary=rectangle(x, 0, 20, 10)), timeout=5).geometry_id
        for x in origins
    ]
    simulations = [
        client.CreateSimulation(api.CreateSimulationRequest(
            geometry_id=geometry, model_class="SocialForceModel", delta_t=0.05), timeout=5).simulation_id
        for geometry in geometries
    ]
    agents = []
    for x, simulation in zip(origins, simulations):
        stage = client.AddWaypointStage(api.AddWaypointStageRequest(
            simulation_id=simulation, point=api.Point(x=x + 12, y=5), distance=0.5), timeout=5).stage_id
        client.AddWaitingSetStage(api.AddWaitingSetStageRequest(
            simulation_id=simulation, points=[api.Point(x=x + 8, y=5)]), timeout=5)
        journey = client.AddJourney(api.AddJourneyRequest(simulation_id=simulation, stage_ids=[stage]),
                                    timeout=5).journey_id
        parameters = Struct()
        parameters.update({"position": [x + 2, 5], "stage_id": stage, "journey_id": journey})
        agents.append(client.CreateAgent(api.CreateAgentRequest(
            simulation_id=simulation, agent_model_class="SocialForceModel",
            agent_model_parameters=parameters), timeout=5).agent_id)
    for x, simulation, agent in zip(origins, simulations, agents):
        response = client.GetAgentsInRegion(api.GetAgentsInRegionRequest(
            simulation_id=simulation, region=rectangle(x + 1, 4, 2, 2)), timeout=5)
        assert list(response.agent_ids) == [agent], response
        client.Iterate(api.IterateRequest(simulation_id=simulation, count=10), timeout=5)
        response = client.GetCorePropertiesOfAllAgents(
            api.GetCorePropertiesOfAllAgentsRequest(simulation_id=simulation), timeout=5)
        assert x + 2 < response.properties[agent].position.x < x + 6, response


with ThreadPoolExecutor(max_workers=2) as executor:
    server = grpc.server(executor)
    bridge = JuPedSimServiceServicer(debug=str(Path("simulation1.py").resolve()))
    service.add_JuPedSimServiceServicer_to_server(bridge, server)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    try:
        with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
            check_simulations(service.JuPedSimServiceStub(channel))
    finally:
        server.stop(0).wait()
        for script in bridge._manager._scripts.values():
            script._file.close()
for replay in ("simulation1.py", "simulation2.py"):
    subprocess.run([sys.executable, replay], check=True, timeout=20)
print("Both simulations used their own geometry.")
