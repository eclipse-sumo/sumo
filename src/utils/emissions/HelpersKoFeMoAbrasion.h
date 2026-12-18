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
/// @file    HelpersKoFeMoAbrasion.h
/// @author  Yun-Pang Flötteröd
/// @author  Michael Behrisch
/// @date    Mon, 30.11.2026
///
// Helper methods for the abrasion computation based on the KoFeMo project result
/****************************************************************************/
#pragma once
#include <config.h>

#include <vector>
#include <limits>
#include <cmath>
#include <utils/common/StdDefs.h>
#include <utils/geom/GeomHelper.h>
#include <utils/common/SUMOVehicleClass.h>
#include "EnergyParams.h"
#include "PollutantsInterface.h"


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class HelpersKoFeMoPollutantsInterface::EmissionType::PM
 * @brief Helper methods for KoFeMo-based PollutantsInterface::EmissionType::PM emission computation
 *
 * The parameter are stored per vehicle class; 4 *2 parameters are used,
 * sorted by the pollutant (PollutantsInterface::EmissionType::PM1, PollutantsInterface::EmissionType::PM25, PollutantsInterface::EmissionType::PM10, PollutantsInterface::EmissionType::PM100), and 2 souorces 
 * (brake and tire), and the function part with the coefficients 
 * (cb0, cb1, cb2, ct0, ct2, ct3).
 * todo: add air-borne factors (af_t for tire and af_b for braking) in the
 * vehicle-specific parameters?
 * todo: calculate PollutantsInterface::EmissionType::PM_tire with f[0], f[1] and f[2] and 
 * PollutantsInterface::EmissionType::PM_brake with f[3], f[4] and f[5]
 * todo: calculate PollutantsInterface::EmissionType::PM_air: PollutantsInterface::EmissionType::PM_tire_air = PollutantsInterface::EmissionType::PM_tire * af_t and PollutantsInterface::EmissionType::PM_brake * af_b
 * A part of PollutantsInterface::EmissionType::PM in air could be deposited on surface. Should it be considered?
 * todo: calculate PollutantsInterface::EmissionType::PM_surface: PollutantsInterface::EmissionType::PM_tire_surface = PollutantsInterface::EmissionType::PM_tire * (1-af_t) and 
 * PollutantsInterface::EmissionType::PM_brake_surface = PollutantsInterface::EmissionType::PM_brake * (1-af_b)
 * todo: output each calculate PollutantsInterface::EmissionType::PM
 */
class HelpersKoFeMoAbrasion : public PollutantsInterface::Helper {
private:
    static const int KoFeMoAbrasion_BASE = 8 << 16;

public:
    /** @brief Constructor (initializes myEmissionClassStrings)
     */
    HelpersKoFeMoAbrasion():
    PollutantsInterface::Helper("KoFeMoAbrasion",KoFeMoAbrasion_BASE,KoFeMoAbrasion_BASE){}

    inline double compute(const SUMOEmissionClass c, const PollutantsInterface::EmissionType e, const double v, const double a, const double slope, const EnergyParams* param) const {
        const double cr = 0.012;
        const double rho = 1.2;
        const double CdA = 0.9;
        const double lambda = 0.55;
        const double h = 0.65;
        const double L = 2.99;
        const double ay = 0.;
        const double defaultMass = 1830;
        const double m = param->getTotalMass(defaultMass, 0.);
        const double Fx = m * a + cr * m * GRAVITY + 0.5 * rho * CdA * v * v;
        const double Fy = m * ay;
        const double FzF = lambda * m * GRAVITY - m * a * (h / L);
        const double FzR = (1 - lambda) * m * GRAVITY + m * a * (h / L);
        const double FxF = lambda * Fx;
        const double FxR = (1 - lambda) * Fx;
        const double FyF = lambda * Fy;
        const double FyR = (1 - lambda) * Fy;
        
        double PBrake = MAX2(-Fx * v, 0.) / 1000;
        if (v < 1.8 / 3.6) {
            PBrake = 0.;
        }

        double PTire = (v / 1000) * ((FxF * FxF / (20 * FzF) + FyF * FyF / (12 * FzF)) + (FxR * FxR / (20 * FzR) + FyR * FyR / (12 * FzR)));
        if (v < 5. / 3.6) {
            PTire = 0.;
        }

        double qsf = 0;
        switch (e) {
        case PollutantsInterface::EmissionType::PM1_BRAKE_AIR:
        case PollutantsInterface::EmissionType::PM1_BRAKE_ROAD:
            qsf = 1.0046 * PBrake;
            break;
        case PollutantsInterface::EmissionType::PM1_TIRE_AIR:
        case PollutantsInterface::EmissionType::PM1_TIRE_ROAD:
            qsf = 0.96016 * PTire;
            break;
        case PollutantsInterface::EmissionType::PM2_5_BRAKE_AIR:
        case PollutantsInterface::EmissionType::PM2_5_BRAKE_ROAD:
            qsf = 3.3418 * PBrake;
            break;
        case PollutantsInterface::EmissionType::PM2_5_TIRE_AIR:
        case PollutantsInterface::EmissionType::PM2_5_TIRE_ROAD:
            qsf = 2.7109 * PTire;
            break;
        case PollutantsInterface::EmissionType::PM10_BRAKE_AIR:
        case PollutantsInterface::EmissionType::PM10_BRAKE_ROAD:
            qsf = 4.1165 * PBrake;
            break;
        case PollutantsInterface::EmissionType::PM10_TIRE_AIR:
        case PollutantsInterface::EmissionType::PM10_TIRE_ROAD:
            qsf = 4.755 * PTire;
            break;
        case PollutantsInterface::EmissionType::PM100_BRAKE_AIR:
        case PollutantsInterface::EmissionType::PM100_BRAKE_ROAD:
            qsf = 30.411 * PBrake;
            break;
        case PollutantsInterface::EmissionType::PM100_TIRE_AIR:
        case PollutantsInterface::EmissionType::PM100_TIRE_ROAD:
            qsf = 285.97 * PTire;
            break;
        default:
            return 0;
        }

        return qsf;

    }
};
