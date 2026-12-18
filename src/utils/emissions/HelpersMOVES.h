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
// Emission model reproducing US EPA MOVES exhaust, brake and tire wear from a data directory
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
 * are registered lazily from its running.csv. The option moves-time-offset is read on every lookup.
 *
 * MOVES assigns one operating mode per whole second and its braking rule needs the previous three seconds.
 * The per-vehicle history therefore lives in a ModelState owned by the vehicle's EnergyParams and is advanced
 * exactly once per simulation step by updateState: called from MSVehicle::executeMove (before the vehicle moves, so
 * with the state written at the previous step, t - DELTA_T, which is the sample time it passes) and, for a vehicle
 * whose exit from a parking area is blocked (no executeMove), from MSVehicleTransfer as an idle step.
 * A micro vehicle gets its state from initState in its insertion step, which has no executeMove (insertion comes
 * after the movements): initState creates the state if needed, sets the mode of the insertion speed and books a
 * marked departure, so the emission output of that step already uses the state.
 * compute() then returns the rates of the mode (and condition) held by that state, whatever the speed and
 * acceleration it is given, so every consumer of the step (device, emission output, TraCI) agrees.
 *
 * Without a state (EnergyParams without a ModelState, none at all, or the shared vType-level ones: emissionsMap,
 * the routers, edge-data defaults, mesoscopic vehicles, which are not hooked) compute() falls back to the stateless
 * mode: no history, dv = acceleration over one second, the condition of hour 0. This
 * includes the mesoscopic simulation (MSMEVehicleControl and the meso edge emissions never call updateState), so
 * meso runs and routing weights always use the hour-0 condition; a data directory whose hours map to different
 * conditions is reported once (warning) when the stateless mode is used.
 *
 * The fuel columns of running.csv (fuel_gh, fuel_mlh) are the per-mode fuel mass and volume already converted with
 * the energy content and density of each fuel actually burned (a flex-fuel class burns mostly gasoline), so the
 * model needs no per-class fuel table.
 *
 * Start exhaust: a vehicle books one start when it departs with the parameter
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
 * Brake and tire wear: with the optional wear.csv the brake PM2.5 of each step is the
 * rate of the second's running mode taken raw (501 standing still has its own rate, not idle's) and the tire PM2.5 the
 * rate of the second's tire speed band (MOVESOpMode::tireMode, 400 standing still), both sampled with the running
 * mode. Wear follows the vehicle's motion, not its engine: an engine that is off (EnergyParams::isEngineOff) zeroes
 * the exhaust only, and a vehicle parked off the road (EnergyParams::isParking, e.g. blocked from leaving its parking)
 * has no wear. SUMO latches the parking until the end of the vehicle's first executeMove after it, so the step it
 * re-enters the road still counts as parked, and so does the next one for the emission device (whose update comes
 * before the latch is released; that step's emission-output row already has wear), as with the engine-off latch. The
 * vehicle stands there (brake 501, tire 400), whose rates are 0 in MOVES's data.
 * PMx is chosen by the option moves-pm: exhaust (running + start, the default), brake, tire or total (their sum); the
 * option moves-pm-size gives PM2.5 (2.5, the default) or PM10 (10): each process's PM2.5 times its ratio of pm10.csv
 * (running exhaust, start exhaust, brake, tire). getPMComponents gives the three components in that size. The wear
 * tables are optional (a data directory may lack wear.csv and pm10.csv): such a directory runs as before with the
 * default options, and the options that need them (brake, tire, total; size 10 needs pm10.csv) are an error naming
 * the missing file at the first class lookup.
 *
 * The tire band is chosen per second from the instantaneous speed: it follows the vehicle's motion, as brake wear
 * does, and needs no knowledge of a link. Constant-speed links agree with MOVES. A MOVES drive-schedule link instead
 * applies one band from the link's mean speed to every second, so it also books tire wear for time stood in a queue;
 * on stop-and-go traces SUMO is 3-9 % below. A speed 0 < v < 0.1 mph is band 401 here.
 *
 * Extended idle and hotelling: with the optional hotelling tables (hotelling.csv,
 * hotelling_mix.csv) a class of source type 62 that has a hotelling mix (MOVES has one for diesel, CNG and electric
 * combination trucks) hotels at a stop whose planned duration, as SUMO latches it at the stop's begin
 * (EnergyParams::getStopDuration, the value isOff() compares), is at least the option moves-hotelling-threshold
 * (seconds, default 3600) and for which SUMO switched the engine off (isOff). The decision is therefore taken once
 * per stop and frozen until the stop ends: a later change of the stop's duration does not change it, and a stop
 * without a planned duration (triggered) never hotels. While it hotels every exhaust quantity is the mix of the
 * hotelling opModes, sum over 200, 201 and 203 of fraction x rate in the condition of the step's hour (204, all off,
 * emits nothing), instead of the engine-off zero; the energy of shore power (203) is electricity at the plug for any
 * fuel (an electric class's other modes are electricity too, as its running ones). Hotelling PM is exhaust (PMx
 * component exhaust); its PM10 uses the ratio of each opMode (pm10.csv hotelling_200/201/203). Brake and tire wear and
 * the start booked after the stop are those described above. A class without a mix (gasoline) keeps the engine-off
 * zero. A data directory without the hotelling tables runs as before until a type-62 vehicle begins such a stop,
 * which is then an error naming the vehicle and the missing file (any fuel: which fuels have a mix is in the
 * tables). Hotelling needs SUMO's engine-off rule (isOff), so the effective threshold is never below the vehicle's
 * shutOffStopDuration: a longer stop with the engine running idles.
 * A vehicle parked off the road is asked by no consumer while it is parked (SUMO gives 0 off the road), so its
 * hotelling cannot be booked per step: the first updateState in the first step after the vehicle is back on the road
 * (stop-output's ended), or in the first step blocked from leaving, books the hotelling of the whole parked period
 * [offSince, that step) as one mass, each hour with its condition, and spreads it over the first whole second at or
 * after that step like a start. The steps from there on are asked as usual.
 *
 * Known edge effects:
 * - A truck still parked off the road when the simulation ends gets no hotelling for that parking (its mass is booked
 *   when it leaves). While it is parked TraCI reads 0, and the mass appears at its exit, not over the parked hours.
 * - The re-entry step of a vehicle leaving a parking (inserted back on the road, no updateState before its row) uses
 *   the condition of the hour it parked in, so a hotelling row there has that hour's rates for one step.
 * - The parked mass is lost when the vehicle is removed by TraCI while it is parked, or when the simulation is
 *   restarted from a saved state (OpModeState is not saved). It is lost or only partly booked if the vehicle
 *   arrives, the simulation ends or a new engine-off stop that does not hotel begins inside the re-entry second.
 * - A mid-second TraCI emission-class change keeps the old class's mode until the next whole second.
 * - A mid-run TraCI emission-class change from MOVES to another model drops the accumulated PM component fields from
 *   tripinfo (their names come from the class at output time).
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
     * @exception ProcessError if the data directory is missing or unreadable, an option is invalid, or the class is
     * missing or incomplete; the reason is written as an error first, the exception carries no text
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
     * An engine which is off by the given param (EnergyParams::isEngineOff, SUMO's shut-off rule) gives 0, except for
     * the brake and tire wear that moves-pm may add to PMx and a truck that hotels (see the class comment).
     * @param[in] c The vehicle emission class
     * @param[in] e the type of emission
     * @param[in] v The vehicle's current velocity [m/s]
     * @param[in] a The vehicle's current acceleration [m/s^2]
     * @param[in] slope The road's slope at vehicle's position [deg]
     * @param[in] param the vehicle's own parameters, which hold the operating-mode state (see class comment)
     */
    double compute(const SUMOEmissionClass c, const PollutantsInterface::EmissionType e, const double v,
                   const double a, const double slope, const EnergyParams* param) const;

    /// @brief the PMx of a step split by process, mg/s in the size of the option moves-pm-size
    struct PMComponents {
        /// @brief running and start exhaust (0 while the engine is off), or hotelling
        double exhaust = 0.;
        double brake = 0.;
        double tire = 0.;
    };

    /** @brief Returns the PMx components of a step (the values PMx sums with moves-pm total)
     * The arguments are those of compute(); brake and tire are 0 without the wear tables (hasWearTables).
     */
    PMComponents getPMComponents(const SUMOEmissionClass c, const double v, const double a, const double slope,
                                 const EnergyParams* param) const;

    /// @brief whether the loaded data directory has the wear tables (wear.csv), so that wear is computed
    bool hasWearTables() const {
        return myHaveWear;
    }

    /// @brief PMx_exhaust, PMx_brake and PMx_tire (the getPMComponents of every step, whatever moves-pm says) when
    /// the data directory has the wear tables, else none (the output of a directory without them stays unchanged)
    std::vector<std::string> extraQuantityNames(const SUMOEmissionClass c) const;

    /// @brief the getPMComponents of the step in the order of extraQuantityNames [mg/s]
    std::vector<double> computeExtra(const SUMOEmissionClass c, const double v, const double a, const double slope,
                                     const EnergyParams* param) const;

    /// @brief The model keeps a per-vehicle operating-mode history
    bool needsState() const {
        return true;
    }

    /** @brief Advances the vehicle's operating-mode state in the step labelled t
     *
     * If sampleTime is the first state time at or after a whole second not yet sampled, (v, slope) becomes that
     * second's sample and the mode is recomputed from the last four samples; otherwise the mode stays. The mode of
     * the whole second k (the state at k) is thus used by the steps labelled k + DELTA_T ... k + 1, the steps that
     * move the vehicle through (k, k + 1]: the emission-output row t carries the mode of second ceil(t) - 1 at any
     * step length dividing a second, which is what opmode.py gives for the 1 Hz fcd state at k. A vehicle inserted
     * at the whole second k0 has its state at k0 sampled. Before the first sample the mode is the one of the
     * current speed with dv = 0. Only the sampled second depends on sampleTime; the call spacing, the engine-off
     * period, the share of a booked start and the condition follow t. A gap since the last
     * sample of more than max(1.5 s, spacing + 0.5 s) (a teleport, a long absence) clears the history, where the
     * spacing is the larger of the step length and the gap between the vehicle's previous two calls: a trajectory
     * with one row every 2 s (emissionsDrivingCycle) keeps its history from its third row on. The condition follows
     * the time of day (hourToCondition[floor((t + moves-time-offset) / 3600) mod 24]). A second call for the same t
     * (after the history started) changes nothing.
     * @param[in] c the vehicle emission class
     * @param[in,out] param the vehicle's own parameters, which own the state; created on the first call
     * @param[in] t the time of the step [ms]
     * @param[in] sampleTime the time of the state v and slope belong to [ms]: t - DELTA_T in the simulation (the
     *            state before the vehicle moves), the row time in emissionsDrivingCycle
     * @param[in] v the vehicle's speed at sampleTime [m/s]
     * @param[in] slope the road slope at the vehicle's position at sampleTime [deg]
     */
    void updateState(const SUMOEmissionClass c, EnergyParams* param, const SUMOTime t, const SUMOTime sampleTime,
                     const double v, const double slope) const;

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

    /// @brief the wear rates of a condition: brake of running mode m at m, brake 501 at BRAKE_STOPPED, tire 400 + i at
    /// FIRST_TIRE + i
    static const int BRAKE_STOPPED = NUM_MODES;
    static const int FIRST_TIRE = NUM_MODES + 1;
    static const int NUM_WEAR = FIRST_TIRE + 17;

    /// @brief the PMx of option moves-pm
    enum class PMComposition {
        EXHAUST,
        BRAKE,
        TIRE,
        TOTAL
    };

    /// @brief the hotelling operating modes 200, 201 and 203 (204 emits nothing); 203 is shore power
    static const int NUM_HOTELLING_MODES = 3;
    static const int SHORE_POWER = 2;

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
        /// @brief brake and tire PM2.5 [g/h] by condition id (layout of NUM_WEAR), NaN where wear.csv has no row
        std::map<int, std::array<double, NUM_WEAR> > wear;
        /// @brief the PM10/PM2.5 ratios of pm10.csv: running exhaust, start exhaust, brake, tire
        bool hasPM10 = false;
        std::array<double, 4> pm10{{1., 1., 1., 1.}};
        /// @brief whether hotelling_mix.csv has a mix for the class, the fractions of 200, 201, 203 in a hotelling hour
        bool hotels = false;
        std::array<double, NUM_HOTELLING_MODES> hotellingMix{{0., 0., 0.}};
        /// @brief hotelling rates (per hour) by condition id, then 200, 201, 203
        std::map<int, std::array<Rates, NUM_HOTELLING_MODES> > hotelling;
        /// @brief the PM10/PM2.5 ratios of pm10.csv hotelling_200, hotelling_201, hotelling_203
        bool hasHotellingPM10 = false;
        std::array<double, NUM_HOTELLING_MODES> hotellingPM10{{1., 1., 1.}};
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
        /// @brief whether lastCallGap cleared the history (an absence, or a slow trajectory's spacing if the next gap
        /// confirms it)
        bool lastCallGapReset = false;
        bool started = false;
        /// @brief the running operating mode for the current second, raw (501 standing still): the brake-wear mode
        int mode = 1;
        /// @brief the tire-wear mode for the current second (MOVESOpMode::tireMode)
        int tireMode = MOVESOpMode::TIRE_STOPPED + 1;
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
        /// @brief the hotelling of an off-road parking booked at the first call after it (see class comment): the mass
        /// per PollutantsInterface::EmissionType (mg; ml for volumetric fuel; Wh) and of the PMx exhaust component in
        /// the size of moves-pm-size, spread over [parkedSecond, parkedSecond + 1)
        bool parkedPresent = false;
        /// parked[PM_X] is always PM2.5 (booked like compute()'s PMx exhaust, without the PM10 ratios); parkedPM is
        /// the PMx exhaust component and follows moves-pm-size
        std::array<double, PollutantsInterface::ELEC + 1> parked{};
        double parkedPM = 0.;
        long long parkedSecond = 0;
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

    /** @brief Books the hotelling of the off-road parking [from, to) in the vehicle's state, each hour's part with
     * that hour's condition, spread over the first whole second at or after to
     */
    void bookParked(const SUMOEmissionClass c, OpModeState& st, const SUMOTime from, const SUMOTime to) const;

    /// @brief the share of the whole second [second, second + 1) carried by the state's current step (0 outside it):
    /// with the device's factor DELTA_T the steps of that second sum to one
    double secondShare(const OpModeState& st, const long long second) const;

    /// @brief the state's booked parking mass of e (or of the PMx exhaust component) as a rate of the current step
    double parkedShare(const OpModeState* st, const PollutantsInterface::EmissionType e, const bool pmComponent) const;

    /// @brief the state held by param, nullptr for the stateless use
    const OpModeState* stateOf(const EnergyParams* param) const;

    /// @brief the running mode (raw), tire mode and condition of the step: the state's, or the stateless ones
    void currentModes(const ClassData& cd, const double v, const double a, const double slope, const OpModeState* st,
                      int& mode, int& tireMode, int& condition) const;

    /** @brief one exhaust pollutant of the step: the running rate of the mode plus the step's share of a booked start
     * @param[in] runningFactor, startFactor multiply the running and the start part (the PM10 ratios)
     */
    double exhaust(const SUMOEmissionClass c, const ClassData& cd, const PollutantsInterface::EmissionType e,
                   const int mode, const int condition, const OpModeState* st, const double runningFactor,
                   const double startFactor) const;

    /// @brief whether the vehicle hotels now: a class with a hotelling mix at an engine-off stop whose latched
    /// planned duration is at least moves-hotelling-threshold
    bool isHotelling(const ClassData& cd, const EnergyParams* param) const;

    /// @brief one pollutant of a hotelling step in compute()'s units: the mix of the hotelling rates of the condition
    /// @param[in] pm10 whether PM is scaled by the hotelling PM10 ratios
    double hotelling(const SUMOEmissionClass c, const ClassData& cd, const PollutantsInterface::EmissionType e,
                     const int condition, const bool pm10) const;

    /// @brief one pollutant of rates r (per hour, or per start), as a rate over the given seconds in compute()'s units
    double emission(const SUMOEmissionClass c, const ClassData& cd, const PollutantsInterface::EmissionType e,
                    const Rates& r, const double seconds) const;

    /// @brief reads all tables of the data directory
    void load(const std::string& dir);

    /// @brief the rates for an operating mode, 501 counting as idle; throws if there is no row
    const Rates& getRates(const ClassData& cd, const int condition, const int mode) const;

    /// @brief seconds added to the simulation time to get the time of day (option moves-time-offset)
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

    /// @brief whether the data directory has wear.csv and pm10.csv (optional, written since brake and tire wear)
    bool myHaveWear;
    bool myHavePM10;

    /// @brief whether the data directory has hotelling.csv and hotelling_mix.csv (optional, written since hotelling)
    bool myHaveHotelling;

    /// @brief the option moves-hotelling-threshold [s]
    double myHotellingThreshold;

    /// @brief the options moves-pm and moves-pm-size (true: PM10)
    PMComposition myPMComposition;
    bool myPM10;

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
