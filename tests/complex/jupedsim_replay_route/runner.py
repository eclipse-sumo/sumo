#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban Mobility; see https://eclipse.dev/sumo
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
# @author  Mark Colley
# @date    2026-12-02

import runpy
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


def simulation_with_route(route_id):
    simulation = Mock()
    simulation.add_route.return_value = SimpleNamespace(id=route_id)
    simulation.route.side_effect = {route_id: simulation.add_route.return_value}.__getitem__
    return simulation


manager_path = Path(__file__).resolve().parents[3] / "tools/jupedsim_grpc/simulation_manager.py"
dependencies = {
    "jupedsim": SimpleNamespace(__version__="2.0.0",
                                CollisionFreeSpeedModel=object,
                                CollisionFreeSpeedModelState=SimpleNamespace,
                                FixedTransition=Mock(),
                                AGENT_LOCATION=object()),
    "jupedsim_pb2": Mock(),
    "shapely": Mock(),
    "google.protobuf": SimpleNamespace(json_format=SimpleNamespace(MessageToDict=dict)),
}
with patch.dict(sys.modules, dependencies):
    namespace = runpy.run_path(str(manager_path))
    manager = namespace["SimulationManager"]()
    script = namespace["SimulationScript"]("replay.py")
    original = simulation_with_route(42)
    original.add_agent.return_value = SimpleNamespace(id=7)
    manager._simulations[1] = original
    manager._region = Mock()
    manager._scripts[1] = script
    try:
        script.write("stage_9 = 9")
        manager.add_journey(1, [9])
        manager.create_agent(1, "CollisionFreeSpeedModel",
                             {"journey_id": 42, "stage_id": 9, "position": [2.0, 5.0]})
    finally:
        script._file.close()

    replay = simulation_with_route(1)
    runpy.run_path("replay.py", init_globals={"simulation": replay, "region": Mock()})
    replay.route.assert_called_once_with(1)
    assert replay.add_agent.call_args.kwargs["route"] is replay.add_route.return_value

print("Replayed the agent on the route allocated by the replay.")
