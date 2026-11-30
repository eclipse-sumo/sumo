/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2007-2026 German Aerospace Center (DLR) and others.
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
/// @file    MSRoutingEngine.h
/// @author  Michael Behrisch
/// @author  Daniel Krajzewicz
/// @author  Jakob Erdmann
/// @date    Tue, 04 Dec 2007
///
// A device that performs vehicle rerouting based on current edge speeds
/****************************************************************************/
#pragma once
#include <config.h>

#include <atomic>
#include <set>
#include <vector>
#include <map>
#include <mutex>
#include <thread>
#include <utils/common/SUMOTime.h>
#include <utils/common/WrappingCommand.h>
#include <utils/router/AStarRouter.h>
#include <microsim/MSEdge.h>
#include <microsim/MSBaseVehicle.h>
#include <microsim/MSRouterDefs.h>
#include <memory>
#include <atomic>
#include <map>
#include <mutex>
namespace RoutingKit {
struct CustomizableContractionHierarchyMetric;
struct CustomizableContractionHierarchyPartialCustomization;
}

#ifdef HAVE_FOX
#include <utils/foxtools/MFXWorkerThread.h>
#endif


// ===========================================================================
// class declarations
// ===========================================================================
class MSTransportable;
class MSVehicleType;
class SUMOSAXAttributes;

// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class MSRoutingEngine
 * @brief A device that performs vehicle rerouting based on current edge speeds
 *
 * The routing-device system consists of in-vehicle devices that perform a routing
 *  and a simulation-wide (static) methods for colecting edge weights.
 *
 * The edge weights container "myEdgeSpeeds" is pre-initialised as soon as one
 *  device is built and is kept updated via an event that adapts it to the current
 *  mean speed on the simulated network's edges.
 *
 * A device is assigned to a vehicle using the common explicit/probability - procedure.
 *
 * A device computes a new route for a vehicle as soon as the vehicle is inserted
 *  (within "enterLaneAtInsertion") - and, if the given period is larger than 0 - each
 *  x time steps where x is the period. This is triggered by an event that executes
 *  "wrappedRerouteCommandExecute".
 */
class MSRoutingEngine {
public:
    typedef SUMOAbstractRouter<MSEdge, SUMOVehicle>::Prohibitions Prohibitions;

    /// @brief initialize constants for using myPriorityFactor
    static void initWeightConstants(const OptionsCont& oc);

    /// @brief intialize period edge weight update
    static void initWeightUpdate(SUMOTime lastAdaption = - 1);

    /// @brief initialize the edge weights if not done before
    static void initEdgeWeights(SUMOVehicleClass svc, SUMOTime lastAdaption = -1, int index = -1);

    /// @brief returns whether any edge weight updates will take place
    static bool hasEdgeUpdates() {
        return myEdgeWeightSettingCommand != nullptr;
    }

    /// @brief Information when the last edge weight adaptation occurred
    static SUMOTime getLastAdaptation() {
        return myLastAdaptation;
    }

    static bool haveExtras() {
        return myHaveExtras;
    }

    /// @brief apply cost modifications from randomness, priorityFactor and preferences
    static inline void applyExtras(const MSEdge* const e, const SUMOVehicle* const v, SUMOTime step, double& effort) {
        if (gWeightsRandomFactor != 1. && v != nullptr) {
            long long int key = v->getRandomSeed() ^ e->getNumericalID();
            if (myDynamicRandomness) {
                key ^= step;
            }
            effort *= (1 + RandHelper::randHash(key) * (gWeightsRandomFactor - 1));
        }
        if (myPriorityFactor != 0) {
            // lower priority should result in higher effort (and the edge with
            // minimum priority receives a factor of 1 + myPriorityFactor
            const double relativeInversePrio = 1 - ((e->getPriority() - myMinEdgePriority) / myEdgePriorityRange);
            effort *= 1 + relativeInversePrio * myPriorityFactor;
        }
        if (gRoutingPreferences && v != nullptr) {
            effort /= MSNet::getInstance()->getPreference(e->getRoutingType(), v->getVTypeParameter());
        }
    }

    /// @brief return the cached route or nullptr on miss
    static ConstMSRoutePtr getCachedRoute(const std::pair<const MSEdge*, const MSEdge*>& key);

    /// @brief the currently published (customized) CCH metric FOR A GIVEN
    /// vehicle class, or nullptr if that class has no CCH metric (then the
    /// caller falls back to A*). Lock-free: a plain atomic pointer read. The
    /// metric objects live for the whole run, so the raw pointer is always
    /// valid; the double buffer guarantees the pointer we hand out is not the
    /// one being customized. Called on the routing hot path -- allocation- and
    /// lock-free.
    static const RoutingKit::CustomizableContractionHierarchyMetric* getPublishedCCHMetric(SUMOVehicleClass vClass, SUMOTime time, const SUMOVehicle* veh);

    /// @brief the free-flow CCH metric for MSNet's routers (TraCI / triggers /
    /// GUI), keyed by vehicle type and filled through MSNet::getTravelTime
    /// with a reference vehicle of the type. Free-flow efforts are static, so
    /// each metric customizes once; a runtime permission change re-customizes
    /// in place. Returns nullptr (-> exact A* fallback) whenever the query
    /// cannot be served by a shared metric: individual or global TraCI edge
    /// weights, a routing mode other than DEFAULT, or a vehicle-specific
    /// type. MAIN-THREAD ONLY -- MSNet's routers never run on the worker
    /// threads, which is what allows the synchronous lazy build and repair.
    static const RoutingKit::CustomizableContractionHierarchyMetric* getFreeflowCCHMetric(SUMOVehicleClass vClass, SUMOTime time, const SUMOVehicle* veh);

    /// @brief the shared CCH topology, built on first demand (used by
    /// MSNet::getRouterTT to construct its CCH router; the device path builds
    /// it through initCCH)
    static MSCCHGraph* ensureCCHGraph();

    static void initRouter(SUMOVehicle* vehicle = nullptr);

    /// @brief initiate the rerouting, create router / thread pool on first use
    static void reroute(SUMOVehicle& vehicle, const SUMOTime currentTime, const std::string& info,
                        const bool onInit = false, const bool silent = false, const Prohibitions& prohibited = {});

    /// @brief initiate the person rerouting, create router / thread pool on first use
    static void reroute(MSTransportable& t, const SUMOTime currentTime, const std::string& info,
                        const bool onInit = false, const bool silent = false, const Prohibitions& prohibited = {});

    /// @brief adapt the known travel time for an edge
    static void setEdgeTravelTime(const MSEdge* const edge, const double travelTime);

    /// @brief deletes the router instance
    static void cleanup();

    /// @brief tears down the CCH state (myCCHLive/myCCHFreeflow/myCCHGraph)
    /// only -- the ref vehicles owned by the CCH metric families hold a raw
    /// MSVehicleType* that MSVehicleControl frees, so this MUST run before
    /// MSNet deletes its MSVehicleControl (cleanup() itself runs far later,
    /// from MSNet::clearAll(), so this is called separately and first; it is
    /// also idempotent/safe to call again from cleanup() afterwards since it
    /// nulls out the pointers it deletes)
    static void cleanupCCH();

    /// @brief returns whether any routing actions take place
    static bool isEnabled() {
        return !myWithTaz && myAdaptationInterval >= 0;
    }

    /// @brief return the vehicle router instance
    static MSVehicleRouter& getRouterTT(const int rngIndex,
                                        SUMOVehicleClass svc,
                                        const Prohibitions& prohibited = {});

    /// @brief return the person router instance
    static MSTransportableRouter& getIntermodalRouterTT(const int rngIndex,
            const Prohibitions& prohibited = {});

    /// @brief whether the router collects bicycle speeds
    static bool hasBikeSpeeds() {
        return myBikeSpeeds;
    }

    /** @brief Returns the effort to pass an edge
    *
    * This method is given to the used router in order to obtain the efforts
    *  to pass an edge from the internal edge weights container.
    *
    * The time is not used, here, as the current simulation state is
    *  used in an aggregated way.
    *
    * @param[in] e The edge for which the effort to be passed shall be returned
    * @param[in] v The vehicle that is rerouted
    * @param[in] t The time for which the effort shall be returned
    * @return The effort (time to pass in this case) for an edge
    * @see DijkstraRouter_ByProxi
    */
    static double getEffort(const MSEdge* const e, const SUMOVehicle* const v, double t);
    static double getEffortBike(const MSEdge* const e, const SUMOVehicle* const v, double t);
    static double getEffortExtra(const MSEdge* const e, const SUMOVehicle* const v, double t);
    static SUMOAbstractRouter<MSEdge, SUMOVehicle>::Operation myEffortFunc;

    /// @brief return current travel speed assumption
    static double getAssumedSpeed(const MSEdge* edge, const SUMOVehicle* veh);

    /// @brief whether taz-routing is enabled
    static bool withTaz() {
        return myWithTaz;
    }

    /// @brief record actual travel time for an edge
    static void addEdgeTravelTime(const MSEdge& edge, const SUMOTime travelTime);

    /** @brief Saves the state (i.e. recorded speeds)
     *
     * @param[in] out The OutputDevice to write the information into
     */
    static void saveState(OutputDevice& out);

    /** @brief Loads the state
     *
     * @param[in] attrs XML attributes describing the current state
     */
    static void loadState(const SUMOSAXAttributes& attrs);

    /// @brief Loads the arcs of a CCH metric that lag behind the speeds
    static void loadCCHMetric(const SUMOSAXAttributes& attrs);

#ifdef HAVE_FOX
    static void waitForAll();
#endif


private:
#ifdef HAVE_FOX
    /**
     * @class RoutingTask
     * @brief the routing task which mainly calls reroute of the vehicle
     */
    class RoutingTask : public MFXWorkerThread::Task {
    public:
        RoutingTask(SUMOVehicle& v, const SUMOTime time, const std::string& info,
                    const bool onInit, const bool silent, const Prohibitions& prohibited)
            : myVehicle(v), myTime(time), myInfo(info), myOnInit(onInit), mySilent(silent), myProhibited(prohibited), myDeferred(nullptr) {}
        ~RoutingTask() {
            delete myDeferred;
        }
        void run(MFXWorkerThread* context);
        /// @brief copies the state of the vehicle that the route is computed from, so that the vehicle may move meanwhile
        void defer();
        /// @brief replaces the route of the vehicle by the one computed from the copied state (see defer)
        void apply();
        /// @brief lets waitForAll run the task on the main thread (see reroute)
        void runOnMain() {
            myOnMain = true;
        }
        bool isOnMain() const {
            return myOnMain;
        }
    private:
        SUMOVehicle& myVehicle;
        const SUMOTime myTime;
        const std::string myInfo;
        const bool myOnInit;
        const bool mySilent;
        const Prohibitions myProhibited;
        MSBaseVehicle::DeferredReroute* myDeferred;
        bool myOnMain = false;
    private:
        /// @brief Invalidated assignment operator.
        RoutingTask& operator=(const RoutingTask&) = delete;
    };

    /// @brief the worker threads computing the routes (MSEdgeControl::WorkerThread, which provides the routers)
    static MFXWorkerThread::Pool* myThreadPool;

    /// @brief the tasks posted since the last waitForAll, which applies the deferred routes in this order
    static std::vector<RoutingTask*> myPendingTasks;

    /// @brief fills the CCH metrics between two barriers (CCHMetricFamily::fill)
    class CustomizeTask : public MFXWorkerThread::Task {
    public:
        CustomizeTask(const double now) : myNow(now) {}
        void run(MFXWorkerThread* context) override;
    private:
        const double myNow;
    };

    /// @brief the thread filling the CCH metrics while the vehicles move (with routing threads), nullptr otherwise
    static MFXWorkerThread::Pool* myCustomizePool;
#endif

    /// @name Network state adaptation
    /// @{

    /** @brief Adapt edge efforts by the current edge states
     *
     * This method is called by the event handler at the end of a simulation
     *  step. The current edge weights are combined with the previously stored.
     *
     * @param[in] currentTime The current simulation time
     * @return The offset to the next call (always 1 in this case - edge weights are updated each time step)
     * @todo Describe how the weights are adapted
     * @see MSEventHandler
     * @see StaticCommand
     */
    static SUMOTime adaptEdgeEfforts(SUMOTime currentTime);

    static double patchSpeedForTurns(const MSEdge* edge, double currSpeed);
    /// @}

    /// @brief initialized edge speed storage into the given containers
    static void _initEdgeWeights(std::vector<double>& edgeSpeeds, std::vector<std::vector<double> >& pastEdgeSpeeds);

    /// @brief returns RNG associated with the current thread
    static SumoRNG* getThreadRNG();

private:
    /// @brief The weights adaptation/overwriting command
    static Command* myEdgeWeightSettingCommand;

    /// @brief Information which weight prior edge efforts have
    static double myAdaptationWeight;

    /// @brief At which time interval the edge weights get updated
    static SUMOTime myAdaptationInterval;

    /// @brief Information when the last edge weight adaptation occurred
    static SUMOTime myLastAdaptation;

    /// @brief The number of steps for averaging edge speeds (ring-buffer)
    static int myAdaptationSteps;

    /// @brief The current index in the pastEdgeSpeed ring-buffer
    static int myAdaptationStepsIndex;

    typedef std::pair<SUMOTime, int> TimeAndCount;

    /// @brief The container of edge speeds
    static std::vector<double> myEdgeSpeeds;
    static std::vector<double> myEdgeBikeSpeeds;

    /// @brief Sum of travel times experienced by equipped vehicles for each edge
    static std::vector<TimeAndCount> myEdgeTravelTimes;

    /// @brief The container of past edge speeds (when using a simple moving average)
    static std::vector<std::vector<double> > myPastEdgeSpeeds;
    static std::vector<std::vector<double> > myPastEdgeBikeSpeeds;

    /// @brief whether taz shall be used at initial rerouting
    static bool myWithTaz;

    /// @brief whether separate speeds for bicycles shall be tracked
    static bool myBikeSpeeds;

    /// @brief The router to use
    static MSRouterProvider* myRouterProvider;

    /// @brief whether the routers of all threads are built
    static std::atomic<bool> myRouterReady;

    /// @brief serialises building the routers when the first queries come from several threads
    static std::mutex myRouterInitLock;

    /// @brief The container of pre-calculated routes
    static std::map<std::pair<const MSEdge*, const MSEdge*>, ConstMSRoutePtr> myCachedRoutes;

    /// @brief Coefficient for factoring edge priority into routing weight
    static double myPriorityFactor;

    /// @brief Minimum priority for all edges
    static double myMinEdgePriority;
    /// @brief the difference between maximum and minimum priority for all edges
    static double myEdgePriorityRange;

    /// @brief whether randomness varies over time
    static bool myDynamicRandomness;

    /// @brief whether extra routing cost modifications are configured
    static bool myHaveExtras;

#ifdef HAVE_FOX
    /// @brief Mutex for accessing the route cache
    static FXMutex myRouteCacheMutex;
#endif

    /// @brief the immutable shared CCH topology (built once), or nullptr if inactive
    static MSCCHGraph* myCCHGraph;
    /// @brief the rerouting device's LIVE metric family over the adaptive
    /// speed tables (see utils/router/CCHMetricFamily.h): metrics are keyed
    /// by vehicle TYPE -- mirroring duarouter's keying -- and filled with an
    /// OWNED reference vehicle of the type, so the type's maximum speed,
    /// vClass speed limits, routing preferences, the bicycle speed table and
    /// one frozen weights.random-factor realization are exact per metric.
    /// nullptr until initCCH.
    static MSCCHMetricFamily* myCCHLive;
    /// @brief the STATIC free-flow metric family behind MSNet's routers
    /// (TraCI / triggers / GUI, all main-thread); built on first query
    static MSCCHMetricFamily* myCCHFreeflow;
    /// @brief construct the unregistered effort-reference vehicle for a
    /// type: never counted, inserted or given devices, with the type's mean
    /// speed factor and a deterministic random seed (the family's
    /// RefVehicleFactory; the slot picks the frozen random-factor
    /// realization, see device.rerouting.cch-ensemble)
    static SUMOVehicle* buildCCHRefVehicle(const MSVehicleType* type, int slot);
    /// @brief build the shared CCH + the live family with one metric per
    /// loaded type, publish initial metrics
    static void initCCH();
    /// @brief build the live family without metrics
    static void buildCCHLive();
    /// @brief the live family restored from a state, built on first use
    static MSCCHMetricFamily* getLoadedCCH();

    /// @brief waits for the fill of the CCH metrics on the customize thread (before the efforts, permissions or dirty lists change)
    static void waitForCustomize();

public:
    /// @brief a runtime permission change (closure / re-opening) hit this
    /// edge: invalidate the graph's primed connection masks and both
    /// families' metrics (queries divert to the exact fallback until the
    /// families re-customize)
    static void invalidateCCHEdge(const MSEdge* e);
private:

private:
    /// @brief Invalidated copy constructor.
    MSRoutingEngine(const MSRoutingEngine&);

    /// @brief Invalidated assignment operator.
    MSRoutingEngine& operator=(const MSRoutingEngine&);


};
