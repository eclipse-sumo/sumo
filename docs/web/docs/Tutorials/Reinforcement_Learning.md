---
title: Reinforcement learning for traffic signal control
---

This tutorial trains a tabular Q-learning agent for one episode at a single intersection. SUMO simulates the traffic. The [SUMO-RL environment](https://github.com/LucasAlegre/sumo-rl) reads the signal and lane states through TraCI, applies the agent's requested green phase, and advances the simulation. It supplies both the network and the traffic demand for this example.

## Setup

Install SUMO and [set `SUMO_HOME` to the installation directory](../Basics/Basic_Computer_Skills.md#sumo_home). In a Python virtual environment, run `python -m pip install sumo-rl==1.4.5`. The example below uses the network and route files shipped with that Python package.

## Run one episode

The agent requests a green phase every five simulated seconds. Its observation contains the current green phase, whether the minimum green time has elapsed, and the normalized density and queue on each incoming lane. The example groups similar traffic conditions by recording whether each normalized value exceeds 0.2. This preserves the binary indicators for the phase and minimum green time. The `queue` reward is the negative number of halted vehicles on the incoming lanes at the decision step. The environment enforces the minimum green time and inserts a yellow phase when switching between green phases.

```python
from importlib.resources import files

import numpy as np
from sumo_rl import SumoEnvironment
from sumo_rl.agents import QLAgent

scenario = files("sumo_rl").joinpath("nets", "2way-single-intersection")
env = SumoEnvironment(
    net_file=str(scenario / "single-intersection.net.xml"),
    route_file=str(scenario / "single-intersection-horizontal.rou.xml"),
    single_agent=True,
    num_seconds=300,
    delta_time=5,
    reward_fn="queue",
)
try:
    seed = 42
    np.random.seed(seed)
    observation, info = env.reset(seed=seed)
    actions = env.action_space
    actions.seed(seed)
    agent = QLAgent(tuple(observation > 0.2), env.observation_space, actions)
    decisions = 0
    while True:
        observation, reward, terminated, truncated, info = env.step(agent.act())
        agent.learn(tuple(observation > 0.2), reward)
        decisions += 1
        if terminated or truncated:
            break
    print(f"{decisions} decisions, total reward {agent.acc_reward}")
finally:
    env.close()
```

At 300 simulated seconds the episode ends after 60 decisions. For a performance comparison, evaluate the trained policy with exploration disabled on traffic demand and seeds held out from training. Run a fixed-time signal on the same demand and seeds. Compare the number of vehicles that completed their trips and use [trip information](../Simulation/Output/TripInfo.md) for trip duration and waiting time. A fixed simulation horizon can leave vehicles waiting at the junction when the episode ends.

For direct control of the signal program through the Python API, see [Traffic light control with TraCI](TraCI4Traffic_Lights.md).
