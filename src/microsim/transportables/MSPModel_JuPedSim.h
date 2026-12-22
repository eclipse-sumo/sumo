/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2014-2026 German Aerospace Center (DLR) and others.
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
/// @file    MSPModel_JuPedSim.h
/// @author  Gregor Laemmel
/// @author  Benjamin Coueraud
/// @author  Michael Behrisch
/// @author  Jakob Erdmann
/// @date    Mon, 13 Jan 2014
///
// The pedestrian following model that can instantiate different pedestrian models
// that come with the JuPedSim third-party simulation framework.
/****************************************************************************/
#pragma once
#include <config.h>
#include <vector>
#include <map>
#include <geos_c.h>
#include <utils/common/StopWatch.h>
#include <utils/shapes/ShapeContainer.h>
#include <microsim/MSNet.h>
#include "MSPModel_Interacting.h"

#ifdef _MSC_VER
#pragma warning(push)
// mask warnings about int conversion (4267), class layout (4371),
//  inline function (4514 4710 4711), reinterpret_cast (4946) in protobuf and
//  pop/push in different files (5031), missing virtual destructors (5204),
//  overrides (4266), casts (4191), 'this' in initializers (4355) in boost
//  deprecations in grpc (4996) and unreachable code in protobuf (4702)
#pragma warning(disable: 4191 4266 4267 4355 4371 4514 4702 4710 4711 4946 4996 5031 5204)
#endif
#ifdef HAVE_BOOST
#if __has_include(<boost/process/v1.hpp>)  // Boost 1.86+
#include <boost/process/v1.hpp>
namespace bp = boost::process::v1;
#else
#include <boost/process.hpp>
namespace bp = boost::process;
#endif
#endif
#pragma push_macro("TS")
#pragma push_macro("Min")
#pragma push_macro("Max")
#undef TS
#undef Min
#undef Max
#include <grpcpp/grpcpp.h>
#include "jupedsim.grpc.pb.h"
#pragma pop_macro("TS")
#pragma pop_macro("Min")
#pragma pop_macro("Max")
#ifdef _MSC_VER
#pragma warning(pop)
#endif

// ===========================================================================
// class declarations
// ===========================================================================
class OutputDevice;


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class MSPModel_JuPedSim
 * @brief A pedestrian following model that acts as a proxy for pedestrian models
 * provided by the JuPedSim third-party simulation framework.
 */
class MSPModel_JuPedSim : public MSPModel_Interacting, public ShapeListener {
public:
    typedef int64_t JPS_StageId;
    typedef int64_t JPS_AgentId;
    typedef int64_t JPS_JourneyId;

    MSPModel_JuPedSim(const OptionsCont& oc, MSNet* net);
    ~MSPModel_JuPedSim();

    MSTransportableStateAdapter* add(MSTransportable* person, MSStageMoving* stage, SUMOTime now) override;
    void remove(MSTransportableStateAdapter* state) override;
    SUMOTime execute(SUMOTime time);

    bool usingShortcuts() override {
        return myHaveAdditionalWalkableAreas;
    }
    /// @brief precise lateral positioning when leaving trains is supported by JuPedSim
    bool usingDoors() override {
        return true;
    }
    void registerArrived(const JPS_AgentId agentID);
    void clearState() override;

    class Event : public Command {
    public:
        explicit Event(MSPModel_JuPedSim* model)
            : myModel(model) { }
        SUMOTime execute(SUMOTime currentTime) override {
            return myModel->execute(currentTime);
        }

    private:
        MSPModel_JuPedSim* myModel;
    };

    enum class JPS_Model {
        CollisionFreeSpeed,
        CollisionFreeSpeedV2,
        GeneralizedCentrifugalForce,
        SocialForce
    };

    typedef std::tuple<JPS_StageId, const MSLane*, Position, double> WaypointDesc;

    void polygonChanged(const SUMOPolygon* const poly, const bool added, const bool removed) override;

private:
    /**
    * @class PState
    * @brief Holds pedestrian state and performs updates
    */
    class PState : public MSPModel_InteractingState {
    public:
        PState(MSPerson* person, MSStageMoving* stage, JPS_JourneyId journeyId, JPS_StageId stageId, const std::vector<WaypointDesc>& waypoints);
        ~PState() override;

        void reinit(MSStageMoving* stage, JPS_JourneyId journeyId, JPS_StageId stageId, const std::vector<WaypointDesc>& waypoints);

        inline Position getPosition(const MSStageMoving&, SUMOTime) const override {
            return myRemoteXYPos;
        }
        void setPosition(const double x, const double y, const double z = 0.);

        inline void setAngle(double angle) {
            myAngle = angle;
        }

        inline void setStage(MSStageMoving* const stage) {
            myStage = stage;
        }

        inline void setLane(MSLane* lane) {
            myLane = lane;
        }

        inline void setLanePosition(double lanePosition) {
            myEdgePos = lanePosition;
        }
        const MSEdge* getNextEdge(const MSStageMoving& stage) const override;

        const MSPModel_JuPedSim::WaypointDesc* getNextWaypoint(const int offset = 0) const;

        inline JPS_AgentId getAgentId() const {
            return myAgentId;
        }

        void setAgentId(JPS_AgentId id) {
            myAgentId = id;
            myWaitingToEnter = false;
        }

        /// @brief whether the transportable has finished walking
        bool isFinished() const override {
            return myWaypoints.empty();
        }

        JPS_JourneyId getJourneyId() const {
            return myJourneyId;
        }

        /// @brief first stage of the journey
        JPS_StageId getStageId() const {
            return myStageId;
        }

        bool advanceNextWaypoint() {
            myWaypoints.erase(myWaypoints.begin());
            return myWaypoints.empty();
        }

    private:
        /// @brief id of the journey, needed for modifying it
        JPS_JourneyId myJourneyId;
        JPS_StageId myStageId;
        std::vector<MSPModel_JuPedSim::WaypointDesc> myWaypoints;
        JPS_AgentId myAgentId;
    };

    std::vector<StopWatch<std::chrono::nanoseconds> > myStopWatch;
    /// @brief The random number generator for fluctuations on insertion
    SumoRNG myRNG;

    /// @brief The network on which the simulation runs.
    MSNet* const myNetwork;

    /// @brief The shape container used to add polygons to the rendering pipeline.
    ShapeContainer& myShapeContainer;

    /// @brief Timestep used in the JuPedSim simulator.
    const SUMOTime myJPSDeltaT;

    /// @brief Threshold to decide if a pedestrian has ended its journey or not.
    const double myExitTolerance;

    std::vector<PState*> myPedestrianStates;

    /// @brief The GEOS polygon containing all computed connected components of the pedestrian network.
    GEOSGeometry* myGEOSPedestrianNetwork; // Kept because the largest component refers to it.

    /// @brief The GEOS polygon representing the largest (by area) connected component of the pedestrian network.
    const GEOSGeometry* myGEOSPedestrianNetworkLargestComponent;

    bool myHaveAdditionalWalkableAreas;

    /// @brief The JPS polygon representing the largest connected component of the pedestrian network.
    int64_t myJPSGeometry = -1; // Kept because of dynamic geometry switching and JPS_Simulation object.

    /// @brief The JPS polygon representing the largest connected component plus carriages and ramps.
    int64_t myJPSGeometryWithTrainsAndRamps = -1;
    std::string myJPSModel;
    /// @brief major version of the JuPedSim server (0 if unknown)
    int myJPSMajorVersion = 0;
    int64_t myJPSSimulation;
#ifdef HAVE_BOOST
    std::unique_ptr<bp::child> myJuPedSimServer = nullptr;
#endif
    std::shared_ptr<grpc::Channel> myGrpcChannel;
    std::unique_ptr<sumo_jupedsim_api::JuPedSimService::Stub> myGrpcStub;

    /// @brief Structure that keeps data related to vanishing areas (and other types of areas).
    struct AreaData {
        const std::string id;
        const std::string areaType;
        sumo_jupedsim_api::Polygon areaBoundary;
        const Parameterised::Map& params;

        /// @brief The last time a pedestrian was removed in a vanishing area.
        SUMOTime lastRemovalTime;
    };

    /// @brief Array of special areas.
    std::vector<std::unique_ptr<AreaData> > myAreas;

    /// @brief Array of stopped trains, used to detect whether to add carriages and ramps to the geometry.
    std::vector<SUMOTrafficObject::NumericalID> myAllStoppedTrainIDs;

    std::map<const MSLane*, std::pair<JPS_StageId, JPS_StageId>, ComparatorNumericalIdLess> myCrossingWaits;
    std::map<JPS_StageId, std::pair<const MSLane*, bool> > myCrossings;
    std::map<const MSLane*, JPS_StageId, ComparatorNumericalIdLess> myLaneCenters;

    static const int GEOS_QUADRANT_SEGMENTS;
    static const double GEOS_MITRE_LIMIT;
    static const double GEOS_MIN_AREA;
    static const double GEOS_BUFFERED_SEGMENT_WIDTH;
    static const RGBColor PEDESTRIAN_NETWORK_COLOR;
    static const RGBColor PEDESTRIAN_NETWORK_CARRIAGES_AND_RAMPS_COLOR;
    static const std::string PEDESTRIAN_NETWORK_ID;
    static const std::string PEDESTRIAN_NETWORK_CARRIAGES_AND_RAMPS_ID;
    static const std::vector<MSPModel_JuPedSim::PState*> noPedestrians;

    void initialize(const OptionsCont& oc);
    void tryPedestrianInsertion(PState* state, const Position& p);
    JPS_StageId addWaypoint(const std::string& agentID, WaypointDesc& waypoint, const MSStageMoving* const finalStage);
    static GEOSGeometry* createGeometryFromCenterLine(PositionVector centerLine, double width, int capStyle);
    static GEOSGeometry* createGeometryFromShape(PositionVector shape, std::string junctionID = std::string(""), std::string shapeID = std::string(""), bool isInternalShape = false);
    GEOSGeometry* buildPedestrianNetwork(MSNet* network);
    static GEOSCoordSequence* convertToGEOSPoints(PositionVector shape);
    static void convertToJPSPoints(const GEOSGeometry* geometry, sumo_jupedsim_api::Polygon* into);
    static PositionVector convertToSUMOPoints(const GEOSGeometry* geometry);
    static double getLinearRingArea(const GEOSGeometry* linearRing);
    void removePolygonFromDrawing(const std::string& polygonId);
    void preparePolygonForDrawing(const GEOSGeometry* polygon, const std::string& polygonId, const RGBColor& color);
    static const GEOSGeometry* getLargestComponent(const GEOSGeometry* polygon, int& nbrComponents, double& maxArea, double& totalArea);
    int64_t buildJPSGeometryFromGEOSGeometry(const GEOSGeometry* polygon);
    static void dumpGeometry(const GEOSGeometry* polygon, const std::string& filename, bool useGeoCoordinates = false);
    static double getRadius(const MSVehicleType& vehType);
    JPS_StageId addWaitingSet(const MSLane* const crossing, const bool entry);

    template <class Request, class Response>
    Response
    callGrpc(grpc::Status(sumo_jupedsim_api::JuPedSimService::Stub::*method)(grpc::ClientContext*, const Request&, Response*),
             Request& request, const std::string& what, const bool warnOnly = false) {
        myStopWatch[0].start();
        grpc::ClientContext context;
        Response response;
        request.set_simulation_id(myJPSSimulation);
        const grpc::Status status = ((*myGrpcStub).*method)(&context, request, &response);
        myStopWatch[0].stop();
        if (!status.ok()) {
            if (!warnOnly) {
                throw ProcessError(what + status.error_message());
            }
            WRITE_WARNING(what + status.error_message());
        }
        return response;
    }
};
