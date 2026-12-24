/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2001-2026 German Aerospace Center (DLR) and others.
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
/// @file    CHRouterWrapper.h
/// @author  Jakob Erdmann
/// @author  Laura Bieker
/// @author  Michael Behrisch
/// @date    March 2012
///
// Wraps multiple CHRouters for different vehicle types
/****************************************************************************/
#pragma once
#include <config.h>

#include <string>
#include <functional>
#include <vector>
#include <set>
#include <tuple>
#include <memory>
#include <limits>
#include <algorithm>
#include <iterator>
#include <utils/common/SysUtils.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/StdDefs.h>
#include <utils/router/SUMOAbstractRouter.h>
#include <utils/common/SUMOVehicleClass.h>
#include "CHRouter.h"
#include "DijkstraRouter.h"

#ifdef HAVE_FOX
#include <utils/foxtools/MFXWorkerThread.h>
#endif


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class CHRouterWrapper
 * @brief Computes the shortest path through a contracted network
 *
 * The template parameters are:
 * @param E The edge class to use (MSEdge/ROEdge)
 * @param V The vehicle class to use (MSVehicle/ROVehicle)
 *
 * The router is edge-based. It must know the number of edges for internal reasons
 *  and whether a missing connection between two given edges (unbuild route) shall
 *  be reported as an error or as a warning.
 *
 */
template<class E, class V>
class CHRouterWrapper: public SUMOAbstractRouter<E, V> {

public:
    /** @brief Constructor
     */
    CHRouterWrapper(const std::vector<E*>& edges, const bool ignoreErrors, typename SUMOAbstractRouter<E, V>::Operation operation,
                    const SUMOTime begin, const SUMOTime end, const SUMOTime weightPeriod, bool havePermissions, const int numThreads,
                    const bool haveRestrictions = false, const bool ignoreVClass = false, const bool separateSpeedFactors = false) :
        SUMOAbstractRouter<E, V>("CHRouterWrapper", ignoreErrors, operation, nullptr, havePermissions, haveRestrictions),
        myEdges(edges),
        myIgnoreErrors(ignoreErrors),
        myBegin(begin),
        myEnd(end),
        myWeightPeriod(weightPeriod),
        myMaxNumInstances(numThreads),
        myIgnoreVClass(ignoreVClass), mySeparateSpeedFactors(separateSpeedFactors) {
    }

    ~CHRouterWrapper() {
        for (typename RouterMap::iterator i = myRouters.begin(); i != myRouters.end(); ++i) {
            delete i->second;
        }
    }

    virtual void prohibit(const std::map<const E*, RouterProhibition>& toProhibit) override {
        if (toProhibit.size() > 0) {
            WRITE_WARNINGF(TL("Routing algorithm CHWrapper does not support dynamic closing of edges%"), "");
        }
    }

    bool supportsProhibitions() const override {
        return false;
    }

    virtual SUMOAbstractRouter<E, V>* clone() override {
        CHRouterWrapper<E, V>* clone = new CHRouterWrapper<E, V>(myEdges, myIgnoreErrors, this->myOperation, myBegin, myEnd, myWeightPeriod,
                this->myHavePermissions, myMaxNumInstances, this->myHaveRestrictions, myIgnoreVClass, mySeparateSpeedFactors);
        for (const auto& item : myRouters) {
            clone->myRouters[item.first] = static_cast<CHRouterType*>(item.second->clone());
        }
        return clone;
    }


    void setMsgHandler(MsgHandler* const errorMsgHandler) override {
        this->myErrorMsgHandler = errorMsgHandler;
        for (auto item : myRouters) {
            item.second->setMsgHandler(errorMsgHandler);
        }
        if (myFallback != nullptr) {
            myFallback->setMsgHandler(errorMsgHandler);
        }
    }


    bool compute(const E* from, const E* to, const V* const vehicle,
                 SUMOTime msTime, std::vector<const E*>& into, bool silent = false) override {
        const SUMOVehicleClass vClass = myIgnoreVClass || vehicle == nullptr ? SVC_IGNORING : vehicle->getVClass();
        const double maxSpeed = vehicle == nullptr ? std::numeric_limits<double>::max() : vehicle->getMaxSpeed();
        const double speedFactor = mySeparateSpeedFactors && vehicle != nullptr ? vehicle->getChosenSpeedFactor() : 1.0;
        const RouterKey key(vClass, maxSpeed, speedFactor);
        const auto existing = myRouters.find(key);
        if (existing != myRouters.end()) {
            return existing->second->compute(from, to, vehicle, msTime, into, silent);
        }
        // An individual speed factor may belong to a single vehicle. Avoid building a full hierarchy for it.
        if (mySeparateSpeedFactors && (myRouters.size() >= MAX_SPEED_HIERARCHIES
                || (vehicle != nullptr && vehicle->getParameter().wasSet(VEHPARS_SPEEDFACTOR_SET)))) {
            if (myFallback == nullptr) {
                myFallback = std::make_unique<DijkstraRouter<E, V>>(myEdges, myIgnoreErrors, this->myOperation,
                             nullptr, false, nullptr, this->myHavePermissions, this->myHaveRestrictions);
                myFallback->setMsgHandler(this->myErrorMsgHandler);
            }
            return myFallback->compute(from, to, vehicle, msTime, into, silent);
        }
        CHRouterType*& router = myRouters[key];
        router = new CHRouterType(myEdges, myIgnoreErrors, this->myOperation, vClass, myWeightPeriod, false, this->myHaveRestrictions);
        router->setMsgHandler(this->myErrorMsgHandler);
        return router->compute(from, to, vehicle, msTime, into, silent);
    }


private:
    typedef CHRouter<E, V> CHRouterType;

private:
    typedef std::tuple<const SUMOVehicleClass, const double, const double> RouterKey;
    typedef std::map<RouterKey, CHRouterType*> RouterMap;

    /// @brief Maximum hierarchy count per duarouter instance with speed-specific routing.
    static constexpr size_t MAX_SPEED_HIERARCHIES = 8;

    RouterMap myRouters;
    std::unique_ptr<DijkstraRouter<E, V>> myFallback;

    /// @brief all edges with numerical ids
    const std::vector<E*>& myEdges;

    const bool myIgnoreErrors;

    const SUMOTime myBegin;
    const SUMOTime myEnd;
    const SUMOTime myWeightPeriod;
    const int myMaxNumInstances;
    const bool myIgnoreVClass;
    const bool mySeparateSpeedFactors;
};
