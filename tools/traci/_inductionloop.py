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

# @file    _inductionloop.py
# @author  Michael Behrisch
# @author  Daniel Krajzewicz
# @date    2011-03-16

from __future__ import absolute_import
from .domain import Domain
from . import constants as tc


def readVehicleData(result):
    result.readLength()
    nbData = result.readInt()
    data = []
    for _ in range(nbData):
        vehID = result.readTypedString()
        length = result.readTypedDouble()
        entryTime = result.readTypedDouble()
        leaveTime = result.readTypedDouble()
        typeID = result.readTypedString()
        data.append((vehID, length, entryTime, leaveTime, typeID))
    return tuple(data)


_RETURN_VALUE_FUNC = {tc.LAST_STEP_VEHICLE_DATA: readVehicleData}


class InductionLoopDomain(Domain):

    def __init__(self):
        Domain.__init__(self, "inductionloop", tc.CMD_GET_INDUCTIONLOOP_VARIABLE, tc.CMD_SET_INDUCTIONLOOP_VARIABLE,
                        tc.CMD_SUBSCRIBE_INDUCTIONLOOP_VARIABLE, tc.RESPONSE_SUBSCRIBE_INDUCTIONLOOP_VARIABLE,
                        tc.CMD_SUBSCRIBE_INDUCTIONLOOP_CONTEXT, tc.RESPONSE_SUBSCRIBE_INDUCTIONLOOP_CONTEXT,
                        _RETURN_VALUE_FUNC,
                        subscriptionDefault=(tc.LAST_STEP_VEHICLE_NUMBER,))

    def getPosition(self, loopID):
        """getPosition(string) -> double

        Returns the position measured from the beginning of the lane in meters.
        """
        return self._getUniversal(tc.VAR_POSITION, loopID)

    def getLaneID(self, loopID):
        """getLaneID(string) -> string

        Returns the id of the lane the loop is on.
        """
        return self._getUniversal(tc.VAR_LANE_ID, loopID)

    def getLastStepVehicleNumber(self, loopID):
        """getLastStepVehicleNumber(string) -> integer

        Returns the number of vehicles that were on the named induction loop within the last simulation step.
        """
        return self._getUniversal(tc.LAST_STEP_VEHICLE_NUMBER, loopID)

    def getLastStepMeanSpeed(self, loopID):
        """getLastStepMeanSpeed(string) -> double

        Returns the mean speed in m/s of vehicles that were on the named induction loop within the last simulation step.
        """
        return self._getUniversal(tc.LAST_STEP_MEAN_SPEED, loopID)

    def getLastStepVehicleIDs(self, loopID):
        """getLastStepVehicleIDs(string) -> tuple(string)

        Returns the tuple of ids of vehicles that were on the named induction loop in the last simulation step.
        """
        return self._getUniversal(tc.LAST_STEP_VEHICLE_ID_LIST, loopID)

    def getLastStepOccupancy(self, loopID):
        """getLastStepOccupancy(string) -> double

        Returns the percentage of time the detector was occupied by a vehicle.
        """
        return self._getUniversal(tc.LAST_STEP_OCCUPANCY, loopID)

    def getLastStepMeanLength(self, loopID):
        """getLastStepMeanLength(string) -> double

        Returns the mean length in m of vehicles which were on the detector in the last step.
        """
        return self._getUniversal(tc.LAST_STEP_LENGTH, loopID)

    def getTimeSinceDetection(self, loopID):
        """getTimeSinceDetection(string) -> double

        Returns the time in s since last detection.
        """
        return self._getUniversal(tc.LAST_STEP_TIME_SINCE_DETECTION, loopID)

    def getVehicleData(self, loopID):
        """getVehicleData(string) -> tuple((veh_id, veh_length, entry_time, exit_time, vType), ...)

        Returns a complex structure containing several information about vehicles which passed the detector.
        """
        return self._getUniversal(tc.LAST_STEP_VEHICLE_DATA, loopID)

    def getIntervalOccupancy(self, loopID):
        """getIntervalOccupancy(string) -> double

        Returns the percentage of time the detector was occupied by a vehicle
        during the current interval.
        """
        return self._getUniversal(tc.VAR_INTERVAL_OCCUPANCY, loopID)

    def getIntervalMeanSpeed(self, loopID):
        """getIntervalMeanSpeed(string) -> double

        Returns the average speed of vehicles during the current interval.
        """
        return self._getUniversal(tc.VAR_INTERVAL_SPEED, loopID)

    def getIntervalVehicleNumber(self, loopID):
        """getIntervalVehicleNumber(string) -> integer

        Returns the current interval's detection count, which can include vehicles
        still on the detector.
        """
        return self._getUniversal(tc.VAR_INTERVAL_NUMBER, loopID)

    def getIntervalVehicleIDs(self, loopID):
        """getIntervalVehicleIDs(string) -> tuple(string)

        Returns the current interval's detected vehicle IDs, which can include
        vehicles still on the detector.
        """
        return self._getUniversal(tc.VAR_INTERVAL_IDS, loopID)

    def getIntervalPassedVehicleNumber(self, loopID):
        """getIntervalPassedVehicleNumber(string) -> integer

        Returns the number of completed passages during the current interval
        of a microscopic induction loop.
        """
        return self._getUniversal(tc.VAR_INTERVAL_PASSED_VEHICLE_NUMBER, loopID)

    def getIntervalPassedVehicleIDs(self, loopID):
        """getIntervalPassedVehicleIDs(string) -> tuple(string)

        Returns one vehicle ID for each completed passage during the current
        interval of a microscopic induction loop.
        """
        return self._getUniversal(tc.VAR_INTERVAL_PASSED_VEHICLE_IDS, loopID)

    def getLastIntervalOccupancy(self, loopID):
        """getLastIntervalOccupancy(string) -> double

        Returns the percentage of time the detector was occupied by a vehicle
        during the previous interval.
        """
        return self._getUniversal(tc.VAR_LAST_INTERVAL_OCCUPANCY, loopID)

    def getLastIntervalMeanSpeed(self, loopID):
        """getLastIntervalMeanSpeed(string) -> double

        Returns the average speed of vehicles during the previous interval.
        """
        return self._getUniversal(tc.VAR_LAST_INTERVAL_SPEED, loopID)

    def getLastIntervalVehicleNumber(self, loopID):
        """getLastIntervalVehicleNumber(string) -> integer

        Returns the previous interval's detection count, which can include
        vehicles still on the detector at the interval boundary.
        """
        return self._getUniversal(tc.VAR_LAST_INTERVAL_NUMBER, loopID)

    def getLastIntervalVehicleIDs(self, loopID):
        """getLastIntervalVehicleIDs(string) -> tuple(string)

        Returns the previous interval's detected vehicle IDs, which can include
        vehicles still on the detector at the interval boundary.
        """
        return self._getUniversal(tc.VAR_LAST_INTERVAL_IDS, loopID)

    def getLastIntervalPassedVehicleNumber(self, loopID):
        """getLastIntervalPassedVehicleNumber(string) -> integer

        Returns the number of completed passages during the previous interval
        of a microscopic induction loop.
        """
        return self._getUniversal(tc.VAR_LAST_INTERVAL_PASSED_VEHICLE_NUMBER, loopID)

    def getLastIntervalPassedVehicleIDs(self, loopID):
        """getLastIntervalPassedVehicleIDs(string) -> tuple(string)

        Returns one vehicle ID for each completed passage during the previous
        interval of a microscopic induction loop.
        """
        return self._getUniversal(tc.VAR_LAST_INTERVAL_PASSED_VEHICLE_IDS, loopID)

    def overrideTimeSinceDetection(self, loopID, time):
        """overrideTimeSinceDetection(string, double) -> None
        Persistently overrides the measured time since detection with the given value.
        Setting a negative value resets the override
        """
        self._setCmd(tc.VAR_VIRTUAL_DETECTION, loopID, "d", time)
