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
/// @file    TrajectoriesHandler.cpp
/// @author  Michael Behrisch
/// @date    14.03.2014
///
// An XML-Handler for amitran and netstate trajectories
/****************************************************************************/
#include <config.h>

#include <string>
#include <utility>
#include <iostream>
#include <utils/common/UtilExceptions.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/ToString.h>
#include <utils/emissions/PollutantsInterface.h>
#include <utils/emissions/EnergyParams.h>
#include <utils/geom/GeomHelper.h>
#include <utils/common/iodevices/OutputDevice.h>
#include <utils/xml/SUMOSAXHandler.h>
#include <utils/common/SUMOXMLDefinitions.h>
#include "TrajectoriesHandler.h"


// ===========================================================================
// method definitions
// ===========================================================================
TrajectoriesHandler::TrajectoriesHandler(const bool computeA, const bool computeAForward,
        const bool accelZeroCorrection, const SUMOEmissionClass defaultClass, EnergyParams* params,
        long long int attributes, const double defaultSlope, std::ostream* stdOut, OutputDevice* xmlOut) :
    SUMOSAXHandler(""),
    myComputeA(computeA),
    myComputeAForward(computeAForward),
    myAccelZeroCorrection(accelZeroCorrection),
    myDefaultClass(defaultClass),
    myParams(params), myAttributes(attributes),
    myDefaultSlope(defaultSlope), myStdOut(stdOut), myXMLOut(xmlOut), myCurrentTime(-1), myStepSize(TS) {}


TrajectoriesHandler::~TrajectoriesHandler() {}


void
TrajectoriesHandler::myStartElement(int element,
                                    const SUMOSAXAttributes& attrs) {
    bool ok = true;
    switch (element) {
        case SUMO_TAG_TRAJECTORIES:
            myStepSize = attrs.getFloat("timeStepSize") / 1000.;
            break;
        case SUMO_TAG_TIMESTEP:
            myCurrentTime = attrs.getSUMOTimeReporting(SUMO_ATTR_TIME, nullptr, ok);
            break;
        case SUMO_TAG_VEHICLE:
            if (attrs.hasAttribute(SUMO_ATTR_SPEED)) {
                double v = attrs.getFloat(SUMO_ATTR_SPEED);
                double a = INVALID_VALUE;
                double s = INVALID_VALUE;
                checkRowTime(attrs.getString(SUMO_ATTR_ID), myDefaultClass, myCurrentTime);
                writeEmissions(std::cout, attrs.getString(SUMO_ATTR_ID), myDefaultClass, myParams, myAttributes, STEPS2TIME(myCurrentTime), v, a, s);
            } else {
                const std::string acId = attrs.getString(SUMO_ATTR_ACTORCONFIG);
                const std::string id = attrs.getString(SUMO_ATTR_ID);
                if (myEmissionClassByType.count(acId) == 0) {
                    WRITE_WARNINGF(TL("Unknown actor configuration '%' for vehicle '%'!"), acId, id);
                } else {
                    myEmissionClassByVehicle[id] = myEmissionClassByType.count(acId) > 0 ? myEmissionClassByType[acId] : myDefaultClass;
                }
            }
            break;
        case SUMO_TAG_ACTORCONFIG: {
            const std::string id = attrs.getString(SUMO_ATTR_ID);
            const std::string vClass = attrs.getString(SUMO_ATTR_VEHICLECLASS);
            const std::string fuel = attrs.getString(SUMO_ATTR_FUEL);
            const std::string eClass = attrs.getString(SUMO_ATTR_EMISSIONCLASS);
            const double weight = attrs.getOpt<double>(SUMO_ATTR_WEIGHT, id.c_str(), ok, 0.) * 10.;
            myEmissionClassByType[id] = PollutantsInterface::getClass(myDefaultClass, vClass, fuel, eClass, weight);
            break;
        }
        case SUMO_TAG_MOTIONSTATE: {
            const std::string id = attrs.getString(SUMO_ATTR_VEHICLE);
            if (myEmissionClassByVehicle.count(id) == 0) {
                WRITE_WARNINGF(TL("Motion state for unknown vehicle '%'!"), id);
                myEmissionClassByVehicle[id] = myDefaultClass;
            }
            const SUMOEmissionClass c = myEmissionClassByVehicle[id];
            double v = attrs.getFloat(SUMO_ATTR_SPEED) / 100.;
            double a = attrs.hasAttribute(SUMO_ATTR_ACCELERATION) ? attrs.get<double>(SUMO_ATTR_ACCELERATION, id.c_str(), ok) / 1000. : INVALID_VALUE;
            double s = attrs.hasAttribute(SUMO_ATTR_SLOPE) ? RAD2DEG(asin(attrs.get<double>(SUMO_ATTR_SLOPE, id.c_str(), ok) / 10000.)) : INVALID_VALUE;
            const SUMOTime time = attrs.getOpt<int>(SUMO_ATTR_TIME, id.c_str(), ok, INVALID_VALUE);
            checkRowTime(id, c, time);
            if (myXMLOut != nullptr) {
                writeXMLEmissions(id, c, nullptr, time, v, a, s);
            }
            if (myStdOut != nullptr) {
                writeEmissions(*myStdOut, id, c, nullptr, myAttributes, STEPS2TIME(time), v, a, s);
            }
            break;
        }
        default:
            break;
    }
}


void
TrajectoriesHandler::checkRowTime(const std::string& id, const SUMOEmissionClass c, const SUMOTime t) {
    if (t == INVALID_VALUE || !PollutantsInterface::needsState(c)) {
        // the file gives no time to compare, or the model keeps no state (its output stays as it always was)
        return;
    }
    const auto it = myLastRowTime.find(id);
    if (it != myLastRowTime.end() && t <= it->second) {
        // the rows of one trajectory must advance in time: after a jump back (or a repeat) the speeds before it are
        // not the vehicle's history, neither for the acceleration nor for the state of stateful emission models
        if (!myWarnedTimeJump) {
            WRITE_WARNINGF(TL("The time of the trajectory '%' goes from % ms back to % ms or repeats; its history is reset (reported once)."), id, toString(it->second), toString(t));
            myWarnedTimeJump = true;
        }
        myLastV.erase(id);
        myLastSlope.erase(id);
        myStateParams.erase(id);
    }
    myLastRowTime[id] = t;
}


EnergyParams*
TrajectoriesHandler::updateState(const std::string& id, const SUMOEmissionClass c, EnergyParams* params, const SUMOTime t,
                                 const double v, double s) {
    if (!PollutantsInterface::needsState(c)) {
        return params;
    }
    // every trajectory has its own state, so the given parameters are only the secondary ones
    std::unique_ptr<EnergyParams>& own = myStateParams[id];
    if (own == nullptr) {
        own.reset(new EnergyParams(params));
    }
    // a trajectory row is the state at its own time
    PollutantsInterface::updateState(c, own.get(), t, t, v, s == INVALID_VALUE ? myDefaultSlope : s);
    return own.get();
}


const PollutantsInterface::Emissions
TrajectoriesHandler::computeEmissions(const std::string id, const SUMOEmissionClass c,
                                      EnergyParams* params, const SUMOTime t,
                                      double& v, double& a, double& s) {

    if (myComputeA) {
        if (myLastV.count(id) == 0) {
            a = 0.;
        } else {
            a = v - myLastV[id];
        }
        myLastV[id] = v;
        if (myComputeAForward) {
            v -= a;
        }
    }
    if (myAccelZeroCorrection) {
        a = PollutantsInterface::getModifiedAccel(c, v, a, s, params);
    }
    if (a == INVALID_VALUE) {
        throw ProcessError(TL("Acceleration information is missing; try running with --compute-a."));
    }
    if (s == INVALID_VALUE) {
        s = myDefaultSlope;
    }
    params = updateState(id, c, params, t, v, s);
    const PollutantsInterface::Emissions result = PollutantsInterface::computeAll(c, v, a, s, params);
    mySums[id].addScaled(result, myStepSize);
    if (id != "") {
        mySums[""].addScaled(result, myStepSize);
    }
    return result;
}


void
TrajectoriesHandler::writeOptional(std::ostream& o, long long int attributes, const SumoXMLAttr attr, double v) {
    if ((attributes & ((long long int)1 << attr)) != 0) {
        o << ";" << v;
    }
}


bool
TrajectoriesHandler::writeEmissions(std::ostream& o, const std::string id,
                                    const SUMOEmissionClass c,
                                    EnergyParams* params,
                                    long long int attributes,
                                    double t, double& v,
                                    double& a, double& s) {
    if (myComputeA && myLastV.count(id) == 0) {
        myLastV[id] = v;
        myLastSlope[id] = s;
        if (!myComputeAForward) {
            // the consumed row is still the first second of the history of stateful models
            updateState(id, c, params, TIME2STEPS(t), v, s);
        }
        return false;
    }
    if (myComputeAForward) {
        t -= TS;
        const double nextS = s;
        s = myLastSlope[id];
        myLastSlope[id] = nextS;
    }
    const PollutantsInterface::Emissions e = computeEmissions(id, c, params, TIME2STEPS(t), v, a, s);
    o << t;
    writeOptional(o, attributes, SUMO_ATTR_SPEED, v);
    writeOptional(o, attributes, SUMO_ATTR_ACCELERATION, a);
    writeOptional(o, attributes, SUMO_ATTR_SLOPE, s);
    writeOptional(o, attributes, SUMO_ATTR_CO_ABS, e.CO);
    writeOptional(o, attributes, SUMO_ATTR_CO2_ABS, e.CO2);
    writeOptional(o, attributes, SUMO_ATTR_HC_ABS, e.HC);
    writeOptional(o, attributes, SUMO_ATTR_PMX_ABS, e.PMx);
    writeOptional(o, attributes, SUMO_ATTR_NOX_ABS, e.NOx);
    writeOptional(o, attributes, SUMO_ATTR_FUEL_ABS, e.fuel);
    writeOptional(o, attributes, SUMO_ATTR_ELECTRICITY_ABS, e.electricity);
    writeOptional(o, attributes, SUMO_ATTR_AMOUNT, PollutantsInterface::getCoastingDecel(c, v, a, s, params));
    o << std::endl;
    return true;
}


bool
TrajectoriesHandler::writeXMLEmissions(const std::string id,
                                       const SUMOEmissionClass c,
                                       EnergyParams* params,
                                       SUMOTime t, double& v,
                                       double a, double s) {
    if (myComputeA && myLastV.count(id) == 0) {
        myLastV[id] = v;
        if (!myComputeAForward) {
            updateState(id, c, params, t, v, s);
        }
        return false;
    }
    if (myCurrentTime != t) {
        if (myCurrentTime != -1) {
            myXMLOut->closeTag();
        }
        myCurrentTime = t;
        myXMLOut->openTag(SUMO_TAG_TIMESTEP).writeAttr(SUMO_ATTR_TIME, time2string(t));
    }
    const PollutantsInterface::Emissions e = computeEmissions(id, c, params, t, v, a, s);
    myXMLOut->openTag("vehicle").writeAttr("id", id).writeAttr("eclass", PollutantsInterface::getName(c));
    myXMLOut->writeAttr("CO2", e.CO2).writeAttr("CO", e.CO).writeAttr("HC", e.HC).writeAttr("NOx", e.NOx);
    myXMLOut->writeAttr("PMx", e.PMx).writeAttr("fuel", e.fuel).writeAttr("electricity", e.electricity);
    myXMLOut->writeAttr("speed", v).closeTag();
    return true;
}


void
TrajectoriesHandler::writeSums(std::ostream& o, const std::string id) {
    o << "CO:" << mySums[id].CO << std::endl
      << "CO2:" << mySums[id].CO2 << std::endl
      << "HC:" << mySums[id].HC << std::endl
      << "NOx:" << mySums[id].NOx << std::endl
      << "PMx:" << mySums[id].PMx << std::endl
      << "fuel:" << mySums[id].fuel << std::endl
      << "electricity:" << mySums[id].electricity << std::endl;
}


void
TrajectoriesHandler::writeNormedSums(std::ostream& o, const std::string id, const double factor) {
    o << mySums[id].fuel / factor << ","
      << mySums[id].electricity / factor << ","
      << mySums[id].CO2 / factor << ","
      << mySums[id].NOx / factor << ","
      << mySums[id].CO / factor << ","
      << mySums[id].HC / factor << ","
      << mySums[id].PMx / factor << std::endl;
}


/****************************************************************************/
