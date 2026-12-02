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
import sys
from concurrent.futures import ThreadPoolExecutor

import grpc
from google.protobuf.struct_pb2 import Struct

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools", "jupedsim_grpc"))
import jupedsim_pb2 as api
import jupedsim_pb2_grpc as service
from servicer import JuPedSimServiceServicer


def create_simulation(client, geometry, strength, reach):
    parameters = Struct()
    parameters.update({"strength_geometry_repulsion": strength, "range_geometry_repulsion": reach})
    return client.CreateSimulation(api.CreateSimulationRequest(
        geometry_id=geometry, model_class="CollisionFreeSpeedModel", delta_t=0.05,
        model_parameters=parameters), timeout=5).simulation_id


def simulate_near_wall(client, simulation):
    stage = client.AddWaypointStage(api.AddWaypointStageRequest(
        simulation_id=simulation, point=api.Point(x=20, y=0.4), distance=0.1), timeout=5).stage_id
    journey = client.AddJourney(api.AddJourneyRequest(
        simulation_id=simulation, stage_ids=[stage]), timeout=5).journey_id
    parameters = Struct()
    parameters.update({"position": [2, 0.3], "stage_id": stage, "journey_id": journey})
    agent = client.CreateAgent(api.CreateAgentRequest(
        simulation_id=simulation, agent_model_class="CollisionFreeSpeedModel",
        agent_model_parameters=parameters), timeout=5).agent_id
    client.Iterate(api.IterateRequest(simulation_id=simulation, count=20), timeout=5)
    agents = client.GetCorePropertiesOfAllAgents(
        api.GetCorePropertiesOfAllAgentsRequest(simulation_id=simulation), timeout=5)
    return agents.properties[agent].position.y


def check_repulsion(client):
    boundary = api.Polygon(points=[
        api.Point(x=x, y=y) for x, y in ((0, 0), (30, 0), (30, 10), (0, 10))
    ])
    geometry = client.CreateGeometry(api.CreateGeometryRequest(boundary=boundary), timeout=5).geometry_id
    weak = create_simulation(client, geometry, 0.5, 0.03)
    strong = create_simulation(client, geometry, 12.0, 0.6)
    weak_y = simulate_near_wall(client, weak)
    strong_y = simulate_near_wall(client, strong)
    assert strong_y > weak_y + 0.5, (weak_y, strong_y)


with ThreadPoolExecutor(max_workers=2) as executor:
    server = grpc.server(executor)
    service.add_JuPedSimServiceServicer_to_server(JuPedSimServiceServicer(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    try:
        with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
            check_repulsion(service.JuPedSimServiceStub(channel))
    finally:
        server.stop(0).wait()

print("Repulsion settings affected wall clearance independently in both simulations.")
