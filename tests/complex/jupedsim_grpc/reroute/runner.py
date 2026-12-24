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

from concurrent.futures import ThreadPoolExecutor
import os
import sys

import grpc
from google.protobuf.struct_pb2 import Struct

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools", "jupedsim_grpc"))
import jupedsim_pb2 as api  # noqa: E402
import jupedsim_pb2_grpc as service  # noqa: E402
from servicer import JuPedSimServiceServicer  # noqa: E402


def check_reroute(client):
    boundary = api.Polygon(points=[
        api.Point(x=x, y=y) for x, y in ((0, 0), (30, 0), (30, 15), (0, 15))
    ])
    geometry = client.CreateGeometry(api.CreateGeometryRequest(boundary=boundary), timeout=5).geometry_id
    simulation = client.CreateSimulation(api.CreateSimulationRequest(
        geometry_id=geometry, model_class="SocialForceModel", delta_t=0.05), timeout=5).simulation_id

    def waypoint(x):
        return client.AddWaypointStage(api.AddWaypointStageRequest(
            simulation_id=simulation, point=api.Point(x=x, y=5), distance=0.5), timeout=5).stage_id

    def journey(*stages):
        return client.AddJourney(api.AddJourneyRequest(
            simulation_id=simulation, stage_ids=stages), timeout=5).journey_id

    stage = waypoint(22)
    original = journey(stage)
    parameters = Struct()
    parameters.update({"position": [10, 5], "journey_id": original, "stage_id": stage})
    agent = client.CreateAgent(api.CreateAgentRequest(
        simulation_id=simulation, agent_model_class="SocialForceModel",
        agent_model_parameters=parameters), timeout=5).agent_id

    def advance(count):
        client.Iterate(api.IterateRequest(simulation_id=simulation, count=count), timeout=5)
        agents = client.GetCorePropertiesOfAllAgents(
            api.GetCorePropertiesOfAllAgentsRequest(simulation_id=simulation), timeout=5)
        return agents.properties[agent].position.x

    def switch(target):
        client.SwitchAgentJourney(api.SwitchAgentJourneyRequest(
            simulation_id=simulation, agent_id=agent, journey_id=replacement, stage_id=target), timeout=5)

    before = advance(40)
    assert before > 11, before
    first, target = waypoint(25), waypoint(5)
    replacement = journey(first, target)
    try:
        switch(waypoint(18))
    except grpc.RpcError as error:
        assert error.code() == grpc.StatusCode.INVALID_ARGUMENT, error
    else:
        raise AssertionError("An unrelated stage was accepted")
    switch(target)
    after = advance(100)
    assert after < before - 1, (before, after)

    version = client.GetVersion(api.GetVersionRequest(), timeout=5).version
    if int(version.split(".", 1)[0]) >= 2:
        waiting = client.AddWaitingSetStage(api.AddWaitingSetStageRequest(
            simulation_id=simulation, points=[api.Point(x=after + 1, y=5)]), timeout=5).stage_id
        client.SetWaitingSetState(api.SetWaitingSetStateRequest(
            simulation_id=simulation, stage_id=waiting, state=api.ACTIVE), timeout=5)
        replacement = journey(waiting)
        switch(waiting)
        for _ in range(100):
            parked = advance(1)
        state_request = api.GetWaitingSetStateRequest(simulation_id=simulation, stage_id=waiting)
        assert client.GetWaitingSetState(state_request, timeout=5).count_waiting == 1
        speed_request = api.GetDesiredSpeedRequest(simulation_id=simulation, agent_ids=[agent])
        client.SetDesiredSpeedOfAgents(api.SetDesiredSpeedRequest(
            simulation_id=simulation, desired_speeds={agent: 1.2}), timeout=5)
        assert client.GetDesiredSpeedOfAgents(speed_request, timeout=5).desired_speeds[agent] == 0.0
        onward = waypoint(24)
        replacement = journey(onward)
        switch(onward)
        assert client.GetWaitingSetState(state_request, timeout=5).count_waiting == 0
        assert client.GetDesiredSpeedOfAgents(speed_request, timeout=5).desired_speeds[agent] == 1.2
        moved = advance(70)
        assert moved > parked + 1, (parked, moved)


with ThreadPoolExecutor(max_workers=2) as executor:
    server = grpc.server(executor)
    service.add_JuPedSimServiceServicer_to_server(JuPedSimServiceServicer(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    try:
        with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
            check_reroute(service.JuPedSimServiceStub(channel))
    finally:
        server.stop(0).wait()
print("The pedestrian rerouted to the requested later stage.")
