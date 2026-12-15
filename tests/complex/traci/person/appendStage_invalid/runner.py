#!/usr/bin/env python
# -*- coding: utf-8 -*-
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

# @file    runner.py
# @author  Mark Colley
# @date    2026-11-05

"""Invalid replacement indices must leave the person plan and server usable."""

import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib
import traci

traci.start([sumolib.checkBinary("sumo"), "-n", "input_net3.net.xml", "--no-step-log"])
traci.person.add("person", "SC", 20)
traci.person.appendWalkingStage("person", ["SC"], -1)
stage = traci.person.getStage("person", 0)
stage.type = tc.STAGE_ACCESS          
traci.person.appendStage("person", stage) 
print(traci.person.getStage("person", 2))
traci.close()
