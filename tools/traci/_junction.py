# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2011-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    _junction.py
# @author  Michael Behrisch
# @author  Mario Krumnow
# @author  Jakob Erdmann
# @date    2011-03-17

from __future__ import absolute_import
from .domain import Domain
from . import constants as tc


def _readApproaching(result):
    result.read("!Bi")
    approaching = []
    for _ in range(result.readInt()):
        vehID = result.readTypedString()
        willPass = bool(result.read("!BB")[1])
        distance = result.readTypedDouble()
        arrivalTime = result.readTypedDouble()
        leavingTime = result.readTypedDouble()
        approaching.append((vehID, willPass, distance, arrivalTime, leavingTime))
    return tuple(approaching)


class JunctionDomain(Domain):

    def __init__(self):
        Domain.__init__(self, "junction", tc.CMD_GET_JUNCTION_VARIABLE, tc.CMD_SET_JUNCTION_VARIABLE,
                        tc.CMD_SUBSCRIBE_JUNCTION_VARIABLE, tc.RESPONSE_SUBSCRIBE_JUNCTION_VARIABLE,
                        tc.CMD_SUBSCRIBE_JUNCTION_CONTEXT, tc.RESPONSE_SUBSCRIBE_JUNCTION_CONTEXT,
                        {tc.VAR_APPROACHING: _readApproaching})

    def getPosition(self, junctionID, includeZ=False):
        """getPosition(string, bool) -> (double, double) or (double, double, double)

        Returns the coordinates of the center of the junction.
        """
        return self._getUniversal(tc.VAR_POSITION3D if includeZ else tc.VAR_POSITION, junctionID)

    def getShape(self, junctionID):
        """getShape(string) -> tuple((double, double))

        Tuple of 2D positions (cartesian) describing the geometry.
        """
        return self._getUniversal(tc.VAR_SHAPE, junctionID)

    def getIncomingEdges(self, junctionID):
        """getIncomingEdges(string) -> tuple(string)

        Returns the ids of the edges that end at this junction
        """
        return self._getUniversal(tc.INCOMING_EDGES, junctionID)

    def getOutgoingEdges(self, junctionID):
        """getOutgoingEdges(string) -> tuple(string)

        Returns the ids of the edges that start at this junction
        """
        return self._getUniversal(tc.OUTGOING_EDGES, junctionID)

    def getApproaching(self, laneID, targetLaneID):
        """getApproaching(string, string) -> tuple((string, bool, double, double, double))

        Returns the vehicles which are registered as approaching the connection from laneID to targetLaneID
        as tuples (vehicleID, willPass, distance, arrivalTime, leavingTime). The distance to the connection
        is given in m, the estimated times at which the vehicle arrives at and leaves the connection are
        simulation times in s. The distance is INVALID_DOUBLE_VALUE in the mesoscopic model.
        """
        return self._getUniversal(tc.VAR_APPROACHING, laneID, "s", targetLaneID)
