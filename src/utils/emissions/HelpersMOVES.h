/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
/// @file    HelpersMOVES.h
/// @author  Justin Stewart
/// @date    Nov 2026
///
// Emission model reproducing US EPA MOVES running exhaust from a data directory
// written by tools/emissions/moves/importer.py
/****************************************************************************/
#pragma once
#include <config.h>

#include <array>
#include <atomic>
#include <map>
#include <set>
#include <string>
#include <vector>
#include <utils/emissions/EnergyParams.h>
#include <utils/emissions/MOVESOpMode.h>
#include <utils/emissions/PollutantsInterface.h>


// ===========================================================================
// class definitions
// ===========================================================================
/**
 * @class HelpersMOVES
 * @brief Emission classes "MOVES/<sourceType>_<regClass>_<fuelType>_<engTech>_<modelYear>".
 *
 * The data directory (option moves-path) is loaded on the first class lookup and again whenever a lookup finds the
 * option naming another directory (a simulation loaded again in the same process, e.g. traci.load): the classes of the
 * old directory are then forgotten and an unreadable new one is an error, never a silent reuse of the old one. Classes
 * are registered lazily from its running.csv. The option moves.time-offset is read on every lookup.
 *
 * MOVES assigns one operating mode per whole second and its braking rule needs the previous three seconds.
 * The per-vehicle history therefore lives in a ModelState owned by the vehicle's EnergyParams and is advanced
 * exactly once per simulation step by updateState: called from MSVehicle::executeMove (before the vehicle moves) and,
 * for a vehicle whose exit from a parking area is blocked (no executeMove), from MSVehicleTransfer as an idle step.
 * A micro vehicle gets its state from initState in its insertion step, which has no executeMove (insertion comes
 * after the movements): initState creates the state if needed, sets the mode of the insertion speed and books a
 * marked departure, so the emission output of that step already uses the state.
 * compute() then returns the rates of the mode (and condition) held by that state, whatever the speed and
 * acceleration it is given, so every consumer of the step (device, emission output, TraCI) agrees.
 *
 * Without a state (EnergyParams without a ModelState, none at all, or the shared vType-level ones: emissionsMap,
 * the routers, edge-data defaults, mesoscopic vehicles, which are not hooked) compute() falls back to the stateless
 * mode (design spec 5.4 step 5): no history, dv = acceleration over one second, the condition of hour 0. This
 * includes the mesoscopic simulation (MSMEVehicleControl and the meso edge emissions never call updateState), so
 * meso runs and routing weights always use the hour-0 condition; a data directory whose hours map to different
 * conditions is reported once (warning) when the stateless mode is used.
 *
 * The fuel columns of running.csv (fuel_gh, fuel_mlh) are the per-mode fuel mass and volume already converted with
 * the energy content and density of each fuel actually burned (a flex-fuel class burns mostly gasoline), so the
 * model needs no per-class fuel table.
 *
 * Start exhaust (design spec phase 2, 5.1-5.3): a vehicle books one start when it departs with the parameter
 * moves.start true (initState) and whenever it drives off after SUMO switched its engine off for a stop
 * (EnergyParams::isOff; updateState sees the engine on again). The opMode of the start follows the soak time: the
 * measured engine-off time of a restart, the parameter moves.soak (minutes) of a departure, or without it the
 * expected mix of soak.csv for the class's source type and the hour. The rates are those of starts.csv in the
 * condition of the hour of the start. The start's mass is spread evenly over the first whole second at or after the
 * start (for a departure: after the insertion step, which no device counts): each step gets the share of its overlap
 * with that second, so the steps sum to exactly one start for any step length. The step length is DELTA_T, which
 * emissionsDrivingCycle does not set to its row spacing; it books no starts (no vehicle parameters, no stops).
 * starts.csv and soak.csv are optional: a data directory without them runs as before until a start is booked, which
 * is then an error naming the missing file.
 *
 * Known edge effects:
 * - A mid-second TraCI emission-class change keeps the old class's mode until the next whole second.
 */
class HelpersMOVES : public PollutantsInterface::Helper {
private:
    static const int MOVES_BASE = 8 << 16;

public:
    /// @brief Constructor
    HelpersMOVES();

    /** @brief Returns the class with the given name, registering it from the data directory on first use
     * @param[in] eClass the class name, e.g. 21_20_1_1_2018
     * @param[in] vc ignored
     * @exception InvalidArgument if the data directory is missing, unreadable or has no such class
     */
    SUMOEmissionClass getClassByName(const std::string& eClass, const SUMOVehicleClass vc);

    /// @brief Returns the Amitran fuel type of the class (Gasoline, Diesel, CNG or Electricity; E85 flex-fuel classes
    /// report Gasoline, as Amitran has no ethanol fuel and they burn mostly gasoline)
    std::string getFuel(const SUMOEmissionClass c) const;

    /** @brief Returns the Amitran vehicle class of the MOVES source type of the class
     *
     * The mapping is the SUMO vehicle class that tools/emissions/moves/fleet.py (VCLASS) gives the source type,
     * written with the Amitran names: 11 motorcycle -> Motorcycle; 21, 31 passenger -> Passenger; 32 delivery ->
     * Delivery; 41, 42 bus -> UrbanBus; 43 coach -> Coach; 51-54 truck -> Truck; 61, 62 trailer -> Trailer.
     * It is the vehicle class of the amitran trajectory output (--amitran-output).
     */
    std::string getAmitranVehicleClass(const SUMOEmissionClass c) const;

    /** @brief Returns the amount of emitted pollutant (mg/s, ml/s for fuel if volumetric, Wh/s for electricity)
     * An engine which is off by the given param (EnergyParams::isEngineOff, SUMO's shut-off rule) gives 0.
     * @param[in] c The vehicle emission class
     * @param[in] e the type of emission
     * @param[in] v The vehicle's current velocity [m/s]
     * @param[in] a The vehicle's current acceleration [m/s^2]
     * @param[in] slope The road's slope at vehicle's position [deg]
     * @param[in] param the vehicle's own parameters, which hold the operating-mode state (see class comment)
     */
    double compute(const SUMOEmissionClass c, const PollutantsInterface::EmissionType e, const double v,
                   const double a, const double slope, const EnergyParams* param) const;

    /// @brief The model keeps a per-vehicle operating-mode history
    bool needsState() const {
        return true;
    }

    /** @brief Advances the vehicle's operating-mode state to the step beginning at t
     *
     * If t is the first step time at or after a whole second not yet sampled, (v, slope) becomes that second's
     * sample and the mode is recomputed from the last four samples; otherwise the mode stays. Before the first
     * sample the mode is the one of the current speed with dv = 0. A gap since the last
     * sample of more than max(1.5 s, spacing + 0.5 s) (a teleport, a long absence) clears the history, where the
     * spacing is the larger of the step length and the gap between the vehicle's previous two calls: a trajectory
     * with one row every 2 s (emissionsDrivingCycle) keeps its history from its third row on. The condition follows
     * the time of day (hourToCondition[floor((t + moves.time-offset) / 3600) mod 24]). A second call for the same t
     * (after the history started) changes nothing.
     * @param[in] c the vehicle emission class
     * @param[in,out] param the vehicle's own parameters, which own the state; created on the first call
     * @param[in] t the time at the begin of the step [ms]
     * @param[in] v the vehicle's speed at t [m/s]
     * @param[in] slope the road slope at the vehicle's position at t [deg]
     */
    void updateState(const SUMOEmissionClass c, EnergyParams* param, const SUMOTime t, const double v,
                     const double slope) const;

    /** @brief Gives a vehicle inserted at t its operating-mode state, without sampling
     *
     * Creates the state if the vehicle has none and, while its history has not started, sets the mode of the
     * current speed with dv = 0 and the condition of the hour of t, so that the consumers of the insertion step
     * use the vehicle's state and not the stateless hour-0 fallback. The history is left unstarted: the first
     * updateState afterwards behaves as it would without this call.
     * @param[in] c the vehicle emission class
     * @param[in,out] param the vehicle's own parameters, which own the state
     * @param[in] t the time of the insertion step [ms]
     * @param[in] v the vehicle's speed at t [m/s]
     * @param[in] slope the road slope at the vehicle's position at t [deg]
     */
    void initState(const SUMOEmissionClass c, EnergyParams* param, const SUMOTime t, const double v,
                   const double slope) const;

private:
    /// @brief the highest running operating mode id (40)
    static const int NUM_MODES = 41;

    /// @brief the start operating modes 101 (soak under 6 min) to 108 (720 min or more)
    static const int FIRST_START_MODE = 101;
    static const int NUM_START_MODES = 8;

    /// @brief the rates of one operating mode: per hour in the units of running.csv, or per start in those of
    /// starts.csv (kJ, g, ml)
    struct Rates {
        bool present = false;
        double energy = 0.; // kJ/h
        double co2 = 0.;    // g/h
        double nox = 0.;
        double co = 0.;
        double thc = 0.;
        double pm25 = 0.;
        double fuel = 0.;   // g/h of the fuel burned
        bool hasVolume = false;
        double fuelVolume = 0.; // ml/h, not given for CNG (no density)
    };

    /// @brief everything known about one class
    struct ClassData {
        MOVESOpMode::Physics physics{0., 0., 0., 0., 0.};
        int sourceType = 0;
        int fuelType = 0;
        int regClass = 0;
        /// @brief rates by condition id, then operating mode
        std::map<int, std::array<Rates, NUM_MODES> > rates;
        /// @brief start rates by condition id, then start operating mode - FIRST_START_MODE
        std::map<int, std::array<Rates, NUM_START_MODES> > starts;
        /// @brief whether the missing density was already reported (atomic: compute() runs on parallel threads)
        mutable std::atomic<bool> warnedNoDensity{false};
    };

    /// @brief the per-vehicle state: the last four whole-second samples, the mode derived from them, the condition
    struct OpModeState : public EnergyParams::ModelState {
        /// @brief a whole-second sample, speed in mph and slope in radians
        struct Sample {
            double speed = 0.;
            double slope = 0.;
        };
        /// @brief the newest sample first
        std::array<Sample, 4> samples;
        int numSamples = 0;
        /// @brief the last whole second that was sampled (or, mid-second, was already over when the vehicle appeared)
        long long lastSecond = 0;
        /// @brief the time of the last updateState call [ms] and the gap between the last two calls (0: unknown)
        SUMOTime lastCallTime = 0;
        SUMOTime lastCallGap = 0;
        bool started = false;
        /// @brief the running operating mode for the current second
        int mode = 1;
        /// @brief the condition id of the current hour
        int condition = 0;
        /** @brief the begin time [ms] of the first step of the current off period (EnergyParams::isOff()), -1 when
         * the last updateState call saw the engine on. It is the step after the last call before the first call that
         * sees the engine off. EnergyParams::setDynamicValues latches the stop at the end of executeMove, after the
         * updateState hook: for a lane stop reached in the step beginning at T this is T + DELTA_T (the row of step T
         * is already 0), and the first call that sees the engine on again is the one of the step after the departure
         * step (which still sees it off), so the off period is the planned stop duration. A vehicle parked off the
         * road gets no updateState while parked (no executeMove; the MSVehicleTransfer hook only runs for a blocked
         * egress): its first call after the parking, at re-entry or at a blocked egress, still sees the latched stop
         * and gives the step after its last call on the lane (the step it parked in + DELTA_T), as for a lane stop. */
        SUMOTime offSince = -1;
        /// @brief whether the departure was considered for a start (a vehicle departs once; no re-entry books one)
        bool departureDone = false;
        /// @brief the booked start (present: one is booked), per start in the units of starts.csv
        Rates start;
        /// @brief the whole second [startSecond, startSecond + 1) over which the booked start is spread
        long long startSecond = 0;
    };

    /// @brief the hour of the day (0-23) at simulation time t [ms]
    int hourAt(const SUMOTime t) const;

    /// @brief the condition id of the hour of the day at simulation time t [ms]
    int conditionAt(const SUMOTime t) const;

    /** @brief Books a start in the vehicle's state
     * @param[in] c the vehicle emission class
     * @param[in,out] st the vehicle's state
     * @param[in] t the time of the start [ms], whose hour gives the condition and the soak distribution
     * @param[in] first the first step that may carry the start [ms]; the start is in the first whole second at or after
     * @param[in] soakMinutes the soak time, negative for the expected mix of soak.csv
     * @exception ProcessError if the data directory has no start tables or no rates for the start
     */
    void bookStart(const SUMOEmissionClass c, OpModeState& st, const SUMOTime t, const SUMOTime first,
                   const double soakMinutes) const;

    /// @brief one pollutant of rates r (per hour, or per start), as a rate over the given seconds in compute()'s units
    double emission(const SUMOEmissionClass c, const ClassData& cd, const PollutantsInterface::EmissionType e,
                    const Rates& r, const double seconds) const;

    /// @brief reads all tables of the data directory
    void load(const std::string& dir);

    /// @brief the rates for an operating mode, 501 counting as idle; throws if there is no row
    const Rates& getRates(const ClassData& cd, const int condition, const int mode) const;

    /// @brief seconds added to the simulation time to get the time of day (option moves.time-offset)
    double myTimeOffset;

    /// @brief whether the step length warning was given
    mutable std::atomic<bool> myWarnedStepLength;

    /// @brief whether the warning about step lengths above 1 s was given
    mutable std::atomic<bool> myWarnedCoarseStep;

    /// @brief whether the warning about state updates more than 1 s apart (cycles slower than 1 Hz) was given
    mutable std::atomic<bool> myWarnedSparseRows;

    /// @brief whether the warning about the stateless use of a data directory with several conditions was given
    mutable std::atomic<bool> myWarnedStateless;

    /// @brief whether the warning about moves.soak without moves.start was given
    mutable std::atomic<bool> myWarnedSoakWithoutStart;

    /// @brief whether the data directory has starts.csv and soak.csv (optional, written since start exhaust)
    bool myHaveStarts;
    bool myHaveSoak;

    /// @brief the default soak distribution (soak.csv) by source type and hour of the day, fraction per start mode
    std::map<std::pair<int, int>, std::array<double, NUM_START_MODES> > mySoak;

    /// @brief whether all hours of the day map to the same condition
    bool myUniformCondition;

    /// @brief the data directory, set once loaded
    std::string myDir;

    /// @brief the condition id of every hour of the day
    std::array<int, 24> myHourCondition;

    /// @brief all classes of running.csv by name
    std::map<std::string, ClassData> myData;

    /// @brief the index of the next class
    int myIndex;

    /// @brief the registered classes
    std::map<SUMOEmissionClass, const ClassData*> myClasses;
};
