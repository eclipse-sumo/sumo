# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2017-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    __init__.py
# @author Leonhard Luecken
# @author Mirko Barthauer
# @date   2017-04-09

"""
simpla - A simple platooning plugin for TraCI

simpla is a configurable, simple platooning plugin for TraCI.
A platooning configuration has to be created before using.
Its possible elements are given in the example configuration file
'simpla_example.cfg.xml'

Information about vType mappings between original and
platooning vTypes has to be supplied. This can be done directly
in the configuration xml-file by using 'vTypeMapLeader', 'vTypeMapFollower' and 'vTypeMapCatchup'
elements or by reference to seperate files which define the mappings as
'originalVType : mappedVType'

All specified vTypes should be available within the simulation, the "default" type
is optional and used whenever information is missing for some original type
if no default is specified, the original type remains unchanged within the platoon.

For the definition of platooning vTypes for existing basic vTypes,
and generating vTypeMapping-files see the script generateModifiedVTypes.py.

Usage:
1) import simpla into your traci script.
2) After establishing a connection to SUMO with traci, call simpla.load(<configuration_filename>)
3) Only applies to SUMO version < 0.30: After starting simpla, call simpla.update() after each call to
   traci.simulationStep()
4) Optionally query information about current platoons using functions like simpla.getAveragePlatoonSpeed(),
   simpla.getPlatoonIDList(), ...

Notes:
1) simpla changes the vehicle types, speedfactors, and lane changemodes of all connected vehicles.
   If your application does so as well, this might have unintended consequences.
2) Currently, steps of lengths other than DeltaT are not supported (i.e. if traci.simulationStep()
   is called with argument when simpla is running this may yield undesired behaviour).
3) simpla adds subscriptions to VAR_ROAD_ID, VAR_LANE_INDEX (and currently VAR_LANE_ID) and removes them when stopped
"""

import sys
import os

if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    sys.exit("please declare environment variable 'SUMO_HOME'")

import traci  # noqa
from ._utils import openGap  # noqa
from ._utils import SimplaException  # noqa

import simpla._config  # noqa
import simpla._reporting as rp  # noqa
import simpla._platoonmanager  # noqa

warn = rp.Warner("simpla")
_mgr = None
_managers = {}
_useStepListener = 'addStepListener' in dir(traci)
_emergencyDecelImplemented = 'VAR_EMERGENCY_DECEL' in dir(traci.constants)


if not _emergencyDecelImplemented:
    # Old traci version. No emergency decel present.
    if rp.VERBOSITY >= 1:
        warn("Using old traci version assuming emergency decel == decel", True)
    traci.constants.VAR_EMERGENCY_DECEL = 0x7b
    traci.vehicletype.getEmergencyDecel = traci.vehicletype.getDecel


def _connection(connectionLabel):
    if hasattr(traci, "getLabel") and hasattr(traci, "getConnection"):
        return traci.getConnection(traci.getLabel() if connectionLabel is None else connectionLabel)
    if connectionLabel not in (None, "default"):
        raise SimplaException("This TraCI backend does not support named connections.")
    return traci


def _listener(connectionLabel):
    try:
        return _managers.get(_connection(connectionLabel))
    except traci.exceptions.FatalTraCIError:
        if connectionLabel is not None:
            raise
        return None


class _ManagedConnection(traci.StepListener):
    def __init__(self, connection, settings, verbosity):
        self.connection = connection
        self.verbosity = verbosity
        with rp.usingConnection(connection, self.verbosity):
            self.manager = simpla._platoonmanager.PlatoonManager(connection, settings)
        self.listenerID = None

    def step(self, t=0):
        with rp.usingConnection(self.connection, self.verbosity):
            return self.manager.step(t)

    def stop(self):
        with rp.usingConnection(self.connection, self.verbosity):
            self.manager.stop()
        self.detach()

    def detach(self):
        if self.listenerID is None:
            self.cleanUp()
        else:
            self.connection.removeStepListener(self.listenerID)

    def cleanUp(self):
        global _mgr
        if _managers.get(self.connection) is self:
            del _managers[self.connection]
        if _mgr is self.manager:
            _mgr = None


def load(config_filename, connectionLabel=None):
    """Load a platooning configuration for the current or named TraCI connection."""
    global _mgr
    connection = _connection(connectionLabel)
    with rp.usingConnection(connection):
        settings, verbosity = simpla._config.read(config_filename)
    previous = _managers.get(connection)
    if previous is not None:
        if connection is traci:
            # The module-based adapters reuse their handle when a simulation restarts.
            previous.detach()
        else:
            previous.stop()
    listener = _ManagedConnection(connection, settings, verbosity)
    if _useStepListener:
        listener.listenerID = connection.addStepListener(listener)
    _managers[connection] = listener
    _mgr = listener.manager


def stop(connectionLabel=None):
    """Stop the platoon manager for the current or named TraCI connection."""
    listener = _listener(connectionLabel)
    if listener is not None:
        listener.stop()


def update(connectionLabel=None):
    """Run the manager's step manually on TraCI versions without step listeners."""
    listener = _listener(connectionLabel)
    if listener is not None:
        listener.step()
    elif rp.VERBOSITY >= 1:
        warn("call simpla.load(<config_file>) before simpla.update()!")


def _manager(method, connectionLabel):
    listener = _listener(connectionLabel)
    if listener is None:
        raise SimplaException("call simpla.load(<config_file>) before simpla.%s()!" % method)
    return listener.manager


def getAveragePlatoonLength(connectionLabel=None):
    """Return the mean platoon size on the current or named connection."""
    return _manager("getAveragePlatoonLength", connectionLabel).getAveragePlatoonLength()


def getAveragePlatoonSpeed(connectionLabel=None):
    """Return the mean platoon vehicle speed on the current or named connection."""
    return _manager("getAveragePlatoonSpeed", connectionLabel).getAveragePlatoonSpeed()


def getPlatoonIDList(edgeID, connectionLabel=None):
    """Return the platoon IDs currently present on the given edge."""
    return _manager("getPlatoonIDList", connectionLabel).getPlatoonIDList(edgeID)


def getPlatoonLeaderIDList(connectionLabel=None):
    """Return the leader vehicle IDs of all platoons on the connection."""
    return _manager("getPlatoonLeaderIDList", connectionLabel).getPlatoonLeaderIDList()


def getPlatoonInfo(platoonID, connectionLabel=None):
    """Return platoon information, or an empty dict when the ID is unknown."""
    return _manager("getPlatoonInfo", connectionLabel).getPlatoonInfo(platoonID)


def getPlatoonID(vehicleID, connectionLabel=None):
    """Return a vehicle's platoon ID, or -1 when it has no platoon."""
    return _manager("getPlatoonID", connectionLabel).getPlatoonID(vehicleID)
