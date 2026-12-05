#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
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

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa

traci.start([sumolib.checkBinary("sumo-gui"), "-S", "-Q", "-c", "sumo.sumocfg", "--delay", "1",
             "--gui-settings-file", "settings.xml,settings.xml"])
try:
    traci.simulationStep()
    view, second = traci.gui.getIDList()
    print("Initial delay:", traci.gui.getDelay())
    traci.gui.setDelay(view, 2.5)
    print("Delay in the second view:", traci.gui.getDelay(second))
    traci.gui.subscribe(view, (traci.constants.VAR_VIEW_DELAY,))
    traci.gui.setDelay(second, 0)
    traci.simulationStep()
    print("Subscribed delay after reset:", traci.gui.getSubscriptionResults(view)[traci.constants.VAR_VIEW_DELAY])
finally:
    traci.close()
