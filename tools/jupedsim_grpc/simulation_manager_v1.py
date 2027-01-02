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

# @file    simulation_manager_v1.py
# @author  Ralf Leibold
# @author  Michael Behrisch
# @date    2026-12-05

"""Simulation manager for JuPedSim 1.x, overriding all methods whose implementation differs from JuPedSim 2.0."""

import jupedsim as jps
import shapely
from google.protobuf import json_format

import jupedsim_pb2
from simulation_manager import SimulationManager, _render_agent_kwargs


def _geometry_construction(polygon):
    """Render a stored shapely.Polygon back into its construction code."""
    boundary = list(polygon.exterior.coords)
    holes = [list(interior.coords) for interior in polygon.interiors]
    return f"shapely.Polygon({boundary!r}, holes={holes!r})"


class SimulationManagerV1(SimulationManager):

    def _write_geometry(self, script, geometry_id):
        """Emit a geometry's construction once per simulation script."""
        if geometry_id not in script.written_geometries:
            script.written_geometries.add(geometry_id)
            script.write(f"geometry_{geometry_id} = {_geometry_construction(self._geometries[geometry_id])}")

    def create_geometry(self, boundary, obstacles):
        if len(boundary) < 3:
            return None, "boundary needs at least 3 points"
        for obstacle in obstacles:
            if len(obstacle) < 3:
                return None, "each obstacle needs at least 3 points"
        geometry_id = self.generate_geometry_id()
        self._geometries[geometry_id] = shapely.Polygon(boundary, holes=obstacles)
        return dict(geometry_id=geometry_id), None

    def switch_geometry(self, simulation_id, geometry_id):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        if (geometry := self._geometries.get(geometry_id, None)) is None:
            return None, f"geometry ID {geometry_id} unknown"
        try:
            simulation.switch_geometry(geometry)
        except RuntimeError as e:
            return None, str(e)
        if (script := self._script(simulation_id)) is not None:
            self._write_geometry(script, geometry_id)
            script.write(f"simulation.switch_geometry(geometry_{geometry_id})")
        return {}, None

    def _floorfield_cell_size(self, geometry_id):
        return None

    def _construct_simulation(self, jps_model_cls, param_dict, geometry, delta_t, writer, cell_size=None):
        # JuPedSim 1.x has no floor fields
        return jps.Simulation(model=jps_model_cls(**param_dict), geometry=geometry, dt=delta_t,
                              trajectory_writer=writer), ""

    def _adapt_model_parameters(self, model_class, param_dict):
        return param_dict, {}

    def create_agent(self, simulation_id, agent_model_class, parameters):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        if not agent_model_class:
            return None, "agent_model_class must not be empty"
        if not hasattr(jps, agent_model_class):
            return None, f"model {agent_model_class} does not exist in JuPedSim"
        param_dict = {}
        if parameters is not None:
            param_dict = json_format.MessageToDict(parameters)

        # Convert float values back to int where needed for native constructors
        for key in ("journey_id", "stage_id"):
            if key in param_dict and isinstance(param_dict[key], float):
                param_dict[key] = int(param_dict[key])

        jps_model_param_cls = getattr(jps, f"{agent_model_class}AgentParameters")
        agent_params = jps_model_param_cls(**param_dict)
        agent_id = simulation.add_agent(agent_params)
        self._agents[agent_id] = simulation_id
        if (script := self._script(simulation_id)) is not None:
            script.write(
                f"agent_{agent_id} = simulation.add_agent("
                f"jps.{agent_model_class}AgentParameters("
                f"{_render_agent_kwargs(param_dict)}))"
            )
        return dict(agent_id=agent_id), None

    def remove_agents(self, simulation_id, agent_ids):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        # mark_agent_for_removal defers actual removal to the next iterate.
        for agent_id in agent_ids:
            try:
                simulation.mark_agent_for_removal(agent_id)
            except RuntimeError as e:
                return None, str(e)
        if (script := self._script(simulation_id)) is not None:
            script.write(*(
                f"simulation.mark_agent_for_removal(agent_{agent_id})"
                for agent_id in agent_ids
            ))
        return {}, None

    def switch_agent_journey(self, simulation_id, agent_id, journey_id, stage_id):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        try:
            simulation.switch_agent_journey(agent_id, journey_id, stage_id)
        except RuntimeError as e:
            return None, str(e)
        if (script := self._script(simulation_id)) is not None:
            script.write(
                f"simulation.switch_agent_journey(agent_{agent_id}, journey_{journey_id}, stage_{stage_id})"
            )
        return {}, None

    def get_agents_in_region(self, simulation_id, region):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        if len(region) < 3:
            return None, "region needs at least 3 points"
        ring = list(region)
        if ring[0] != ring[-1]:  # agents_in_polygon wants a closed ring
            ring.append(ring[0])
        return dict(agent_ids=simulation.agents_in_polygon(ring)), None

    def get_desired_speed_of_agents(self, simulation_id, agent_ids):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        speeds = {}
        try:
            for agent_id in agent_ids:
                speeds[agent_id] = simulation.agent(agent_id).model.desired_speed
        except (RuntimeError, AttributeError) as e:
            return None, str(e)
        return dict(desired_speeds=speeds), None

    def set_desired_speed_of_agents(self, simulation_id, desired_speeds):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        try:
            for agent_id, speed in desired_speeds.items():
                simulation.agent(agent_id).model.desired_speed = speed
        except (RuntimeError, AttributeError) as e:
            return None, str(e)
        if (script := self._script(simulation_id)) is not None:
            for agent_id, speed in desired_speeds.items():
                script.write(f"simulation.agent(agent_{agent_id}).model.desired_speed = {speed!r}")
        return {}, None

    def add_journey(self, simulation_id, stage_ids):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        journey = jps.JourneyDescription(stage_ids=stage_ids)
        for i in range(1, len(stage_ids)):
            journey.set_transition_for_stage(stage_ids[i-1], jps.Transition.create_fixed_transition(stage_ids[i]))
        journey_id = simulation.add_journey(journey)
        if (script := self._script(simulation_id)) is not None:
            stages = ", ".join(f"stage_{s}" for s in stage_ids)
            lines = [f"journey_description_{journey_id} = jps.JourneyDescription(stage_ids=[{stages}])"]
            for i in range(1, len(stage_ids)):
                lines.append(
                    f"journey_description_{journey_id}"
                    f".set_transition_for_stage(stage_{stage_ids[i - 1]}, "
                    f"jps.Transition.create_fixed_transition("
                    f"stage_{stage_ids[i]}))"
                )
            lines.append(
                f"journey_{journey_id} = simulation.add_journey(journey_description_{journey_id})"
            )
            script.write(*lines)
        return dict(journey_id=journey_id), None

    def add_waypoint_stage(self, simulation_id, x, y, distance):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        key = (simulation_id, x, y, distance)
        if (waypoint_id := self._waypoints.get(key)) is not None:
            return dict(stage_id=waypoint_id), None
        waypoint_id = simulation.add_waypoint_stage((x, y), distance)
        self._stages[waypoint_id] = simulation_id
        self._waypoints[key] = waypoint_id
        if (script := self._script(simulation_id)) is not None:
            script.write(f"stage_{waypoint_id} = simulation.add_waypoint_stage(({x!r}, {y!r}), {distance!r})")
        return dict(stage_id=waypoint_id), None

    def add_waiting_set_stage(self, simulation_id, points):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        if len(points) < 1:
            return None, "waiting set needs at least 1 point"
        stage_id = simulation.add_waiting_set_stage(points)
        self._stages[stage_id] = simulation_id
        if (script := self._script(simulation_id)) is not None:
            script.write(
                f"stage_{stage_id} = simulation.add_waiting_set_stage({points!r})"
            )
        return dict(stage_id=stage_id), None

    def set_waiting_set_state(self, simulation_id, stage_id, state):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        jps_state = (
            jps.WaitingSetState.ACTIVE
            if state == jupedsim_pb2.ACTIVE
            else jps.WaitingSetState.INACTIVE
        )
        try:
            simulation.get_stage(stage_id).state = jps_state
        except (RuntimeError, AttributeError) as e:
            return None, str(e)
        if (script := self._script(simulation_id)) is not None:
            state_name = (
                "ACTIVE" if state == jupedsim_pb2.ACTIVE else "INACTIVE"
            )
            script.write(
                f"simulation.get_stage(stage_{stage_id}).state = jps.WaitingSetState.{state_name}"
            )
        return {}, None

    def get_waiting_set_state(self, simulation_id, stage_id):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        try:
            proxy = simulation.get_stage(stage_id)
            proto_state = (
                jupedsim_pb2.ACTIVE
                if proxy.state == jps.WaitingSetState.ACTIVE
                else jupedsim_pb2.INACTIVE
            )
            return dict(
                state=proto_state,
                count_waiting=proxy.count_waiting(),
                count_targeting=proxy.count_targeting(),
            ), None
        except (RuntimeError, AttributeError) as e:
            return None, str(e)

    def get_core_properties_of_all_agents(self, simulation_id):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        properties = {}
        for agent in simulation.agents():
            properties[agent.id] = jupedsim_pb2.AgentCoreProperties(
                position=jupedsim_pb2.Point(x=agent.position[0], y=agent.position[1]),
                orientation=jupedsim_pb2.Point(x=agent.orientation[0], y=agent.orientation[1]),
            )
        return dict(properties=properties), None

    def iterate(self, simulation_id, count=1):
        if (simulation := self._simulations.get(simulation_id, None)) is None:
            return None, f"simulation ID {simulation_id} unknown"
        if count < 1:
            count = 1
        if (script := self._script(simulation_id)) is not None:
            script.write(f"simulation.iterate(count={count})")
        simulation.iterate(count=count)
        return {}, None
