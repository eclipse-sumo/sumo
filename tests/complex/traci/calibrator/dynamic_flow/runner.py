#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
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
from pathlib import Path

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


# The test network belongs to the checkout, including when SUMO is installed from a wheel.
net = str(Path(__file__).resolve().parents[4] / "sumo" / "three_split.net.xml")
traci.start([sumolib.checkBinary("sumo"), "-n", net, "-a", "input_additional.add.xml",
             "--no-step-log", "--no-duration-log"] + sys.argv[1:])

for begin, end in ((0, 12), (15, 27)):
    traci.calibrator.setFlow("source", begin, end, 1200, -1, "DEFAULT_VEHTYPE", "r")
    traci.simulationStep(end - 2)
    print("interval", begin, "inserted", traci.calibrator.getInserted("source"))
    traci.simulationStep(end + 3)
traci.close()
