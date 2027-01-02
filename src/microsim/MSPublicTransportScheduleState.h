/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026 German Aerospace Center (DLR) and others.
// This program and the accompanying materials are made available under the
// terms of the Eclipse Public License 2.0 which is available at
// https://www.eclipse.org/legal/epl-2.0/
// This Source Code may also be made available under the following Secondary
// Licenses when the conditions for such availability set forth in the Eclipse
// Public License 2.0 are satisfied: GNU General Public License, version 2
// or later which is available at
// https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
// SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later
/****************************************************************************/
/// @file    MSPublicTransportScheduleState.h
/// @author  Codex
/// @date    03 December 2026
/****************************************************************************/
#pragma once
#include <config.h>

#include <iomanip>
#include <istream>
#include <limits>
#include <memory>
#include <sstream>
#include <string>
#include <utility>
#include <utils/common/MsgHandler.h>
#include <utils/common/UtilExceptions.h>
#include <utils/router/PublicTransportEdge.h>
#include "MSBaseVehicle.h"
#include "MSLane.h"
#include "MSRoute.h"

namespace MSPublicTransportScheduleState {
/// @brief Optional state suffix after the regular micro or meso fields.
inline std::string write(const MSBaseVehicle& vehicle, bool saveSchedule) {
    const auto* schedule = vehicle.getBoundedSchedule();
    BoundedPublicTransportSchedule fullSchedule;
    if (schedule == nullptr) {
        if (!saveSchedule) {
            return "";
        }
        const auto& pars = vehicle.getParameter();
        // Use the resolved route so checkpointing cannot resample a route distribution.
        for (const auto& stop : vehicle.getRoute().getStops()) {
            fullSchedule.stops.push_back({stop, true});
            fullSchedule.stops.back().parameters.until += pars.depart;
        }
        for (const auto& stop : pars.stops) {
            fullSchedule.stops.push_back({stop, true});
        }
        schedule = &fullSchedule;
    }
    std::ostringstream state;
    state << ' ' << schedule->stops.size() << std::setprecision(std::numeric_limits<double>::max_digits10);
    for (const auto& call : schedule->stops) {
        const auto& stop = call.parameters;
        state << ' ' << std::quoted(stop.busstop) << ' ' << std::quoted(stop.lane)
              << ' ' << stop.startPos << ' ' << stop.endPos << ' ' << stop.until << ' ' << call.served
              << ' ' << stop.boardingClasses << ' ' << stop.unboardingClasses;
    }
    return state.str();
}


inline SUMOTime shift(SUMOTime time, SUMOTime offset) {
    return time == -1 ? time : time - offset;
}


inline std::unique_ptr<BoundedPublicTransportSchedule> read(std::istream& state, SUMOTime offset, StopParVector& stops) {
    state >> std::ws;
    if (state.eof()) {
        return nullptr;
    }
    int count;
    if (!(state >> count) || count < 0) {
        throw ProcessError(TL("Invalid public transport schedule in vehicle state."));
    }
    auto schedule = std::make_unique<BoundedPublicTransportSchedule>();
    for (int index = 0; index < count; ++index) {
        BoundedPublicTransportSchedule::Stop call;
        auto& stop = call.parameters;
        if (!(state >> std::quoted(stop.busstop) >> std::quoted(stop.lane)
                >> stop.startPos >> stop.endPos >> stop.until >> call.served
                >> stop.boardingClasses >> stop.unboardingClasses)
                || (stop.busstop != "" && MSLane::dictionary(stop.lane) == nullptr)) {
            throw ProcessError(TL("Invalid public transport stop in vehicle state."));
        }
        stop.until = shift(stop.until, offset);
        schedule->stops.push_back(std::move(call));
    }
    // Apply the same time shift to the runtime stops of the saved service.
    for (auto& stop : stops) {
        stop.arrival = shift(stop.arrival, offset);
        stop.until = shift(stop.until, offset);
        stop.started = shift(stop.started, offset);
        stop.ended = shift(stop.ended, offset);
    }
    return schedule;
}
}
