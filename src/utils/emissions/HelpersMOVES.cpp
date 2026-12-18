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
/// @file    HelpersMOVES.cpp
/// @author  Justin Stewart
/// @date    Nov 2026
///
// Emission model reproducing US EPA MOVES exhaust, brake and tire wear from a data directory
// written by tools/emissions/moves/importer.py
/****************************************************************************/
#include <config.h>

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <limits>
#include <utils/common/FileHelpers.h>
#include <utils/common/MsgHandler.h>
#include <utils/common/StdDefs.h>
#include <utils/common/StringTokenizer.h>
#include <utils/common/StringUtils.h>
#include <utils/common/ToString.h>
#include <utils/common/UtilExceptions.h>
#include <utils/geom/GeomHelper.h>
#include <utils/importio/LineReader.h>
#include <utils/options/OptionsCont.h>

#include "HelpersMOVES.h"


// ===========================================================================
// static definitions
// ===========================================================================
namespace {
const double SECONDS_PER_HOUR = 3600.;
const int ELECTRICITY = 9;
/// @brief first MOVES regulatory class of buses and trucks
const int FIRST_HEAVY_REG_CLASS = 41;
/// @brief the running operating modes of MOVES (stopped, 501, uses idle); every condition of a class has all of them
const int RUNNING_MODES[] = {0, 1, 11, 12, 13, 14, 15, 16, 21, 22, 23, 24, 25, 27, 28, 29, 30, 33, 35, 37, 38, 39, 40};
/// @brief the tire-wear operating modes 400 (stopped) to 416
const int FIRST_TIRE_MODE = 400;
const int LAST_TIRE_MODE = 416;
/// @brief the upper soak bounds [min] of the start operating modes 101 to 107 (operatingMode); 108 is any longer soak
const double SOAK_BOUNDS[] = {6., 30., 60., 90., 120., 360., 720.};
/// @brief the source type that hotels (combination long-haul truck), its hotelling operating modes (204: all off)
const int HOTELLING_SOURCE_TYPE = 62;
const int HOTELLING_MODES[] = {200, 201, 203};
const int HOTELLING_OFF = 204;

/// @brief the fuel type field of a class name sourceType_regClass_fuelType_engTech_modelYear, -1 if it has none
int
fuelTypeOfClass(const std::string& name) {
    const std::vector<std::string> parts = StringTokenizer(name, "_").getVector();
    try {
        return parts.size() == 5 ? StringUtils::toInt(parts[2]) : -1;
    } catch (const ProcessError&) {
        return -1;
    }
}

/// @brief a parsed CSV file: the header was checked, every row has as many cells as the header
struct Table {
    std::string file;
    /// @brief whether the header has the optional columns (readTable)
    bool hasOptional = false;
    std::vector<std::vector<std::string> > rows;
    std::vector<int> lines;

    InvalidArgument error(const size_t row, const std::string& msg) const {
        return InvalidArgument(file + ":" + toString(lines[row]) + ": " + msg);
    }

    /// @brief a finite number (nan and inf are refused: they would flow into every emission of the class)
    double number(const size_t row, const size_t col) const {
        double value;
        try {
            value = StringUtils::toDouble(rows[row][col]);
        } catch (const ProcessError&) {
            throw error(row, TLF("'%' is not a number", rows[row][col]));
        }
        if (!std::isfinite(value)) {
            throw error(row, TLF("'%' is not a finite number", rows[row][col]));
        }
        return value;
    }

    /// @brief a finite number that is not negative
    double nonNegative(const size_t row, const size_t col, const std::string& column) const {
        const double value = number(row, col);
        if (value < 0.) {
            throw error(row, TLF("% must not be negative, found %", column, rows[row][col]));
        }
        return value;
    }

    int integer(const size_t row, const size_t col) const {
        try {
            return StringUtils::toInt(rows[row][col]);
        } catch (const ProcessError&) {
            throw error(row, TLF("'%' is not an integer", rows[row][col]));
        }
    }
};

/// @brief reads a CSV file whose header is the given one, or that followed by the optional columns (a later format)
Table
readTable(const std::string& dir, const std::string& name, const std::vector<std::string>& header,
          const std::vector<std::string>& optional = std::vector<std::string>()) {
    std::vector<std::string> extended = header;
    extended.insert(extended.end(), optional.begin(), optional.end());
    Table t;
    t.file = dir + "/" + name;
    LineReader lr(t.file);
    if (!lr.good()) {
        throw InvalidArgument(TLF("Cannot read MOVES data file '%'.", t.file));
    }
    int line = 0;
    bool first = true;
    while (lr.hasMore()) {
        const std::string text = StringUtils::prune(lr.readLine());
        line++;
        if (text.empty()) {
            continue;
        }
        std::vector<std::string> cells = StringTokenizer(text, ",").getVector();
        if (first) {
            first = false;
            t.hasOptional = !optional.empty() && cells == extended;
            if (cells != header && !t.hasOptional) {
                throw InvalidArgument(TLF("%: expected the header '%'% but found '%'.", t.file, joinToString(header, ","),
                                          optional.empty() ? std::string() : TLF(" or '%'", joinToString(extended, ",")), text));
            }
            continue;
        }
        const size_t numCells = t.hasOptional ? extended.size() : header.size();
        if (cells.size() != numCells) {
            throw InvalidArgument(TLF("%:%: expected % cells but found %.", t.file, toString(line), toString(numCells), toString(cells.size())));
        }
        t.rows.push_back(cells);
        t.lines.push_back(line);
    }
    if (first) {
        throw InvalidArgument(TLF("%: the file is empty.", t.file));
    }
    return t;
}
}


// ===========================================================================
// method definitions
// ===========================================================================
HelpersMOVES::HelpersMOVES() :
    PollutantsInterface::Helper("MOVES", MOVES_BASE, -1),
    myTimeOffset(0.),
    myWarnedStepLength(false),
    myWarnedCoarseStep(false),
    myWarnedSparseRows(false),
    myWarnedStateless(false),
    myWarnedSoakWithoutStart(false),
    myHaveStarts(false),
    myHaveSoak(false),
    myHaveWear(false),
    myHavePM10(false),
    myHaveHotelling(false),
    myHotellingThreshold(3600.),
    myPMComposition(PMComposition::EXHAUST),
    myPM10(false),
    myUniformCondition(true),
    myIndex(MOVES_BASE) {
    myHourCondition.fill(-1);
}


void
HelpersMOVES::load(const std::string& dir) {
    std::map<std::string, std::string> meta;
    const Table metadata = readTable(dir, "metadata.csv", {"key", "value"});
    for (const auto& r : metadata.rows) {
        meta[r[0]] = r[1];
    }
    for (const std::string key : {"moves_version", "db_name", "county", "year", "month"}) {
        if (meta.count(key) == 0) {
            throw InvalidArgument(TLF("%: the key '%' is missing.", metadata.file, key));
        }
    }

    const Table conditions = readTable(dir, "conditions.csv", {"hour", "condition"});
    std::array<int, 24> hourCondition;
    hourCondition.fill(-1);
    for (size_t i = 0; i < conditions.rows.size(); i++) {
        const int hour = conditions.integer(i, 0);
        if (hour < 0 || hour > 23 || hourCondition[hour] != -1) {
            throw conditions.error(i, TLF("hour % is out of range or repeated", toString(hour)));
        }
        hourCondition[hour] = conditions.integer(i, 1);
    }
    for (int h = 0; h < 24; h++) {
        if (hourCondition[h] == -1) {
            throw InvalidArgument(TLF("%: there is no condition for hour %.", conditions.file, toString(h)));
        }
    }

    std::map<std::string, ClassData> data;
    const Table physics = readTable(dir, "physics.csv", {"class", "A", "B", "C", "mass", "fixedMassFactor"});
    for (size_t i = 0; i < physics.rows.size(); i++) {
        ClassData& cd = data[physics.rows[i][0]];
        cd.physics = {physics.number(i, 1), physics.number(i, 2), physics.number(i, 3), physics.number(i, 4), physics.number(i, 5)};
        if (!(cd.physics.fixedMassFactor > 0.)) {
            throw physics.error(i, TL("fixedMassFactor must be positive"));
        }
    }
    const Table running = readTable(dir, "running.csv", {"class", "condition", "opMode", "energy_kJh", "co2_gh", "nox_gh", "co_gh", "thc_gh", "pm25_gh", "fuel_gh", "fuel_mlh"});
    for (size_t i = 0; i < running.rows.size(); i++) {
        const auto it = data.find(running.rows[i][0]);
        if (it == data.end()) {
            throw running.error(i, TLF("class '%' has no row in physics.csv", running.rows[i][0]));
        }
        const int mode = running.integer(i, 2);
        if (mode < 0 || mode >= NUM_MODES) {
            throw running.error(i, TLF("unknown running operating mode %", toString(mode)));
        }
        Rates& r = it->second.rates[running.integer(i, 1)][mode];
        r.present = true;
        // energy is negative only for electric classes (regenerative braking); every other rate is a mass per hour
        r.energy = fuelTypeOfClass(running.rows[i][0]) == ELECTRICITY ? running.number(i, 3)
                   : running.nonNegative(i, 3, "energy_kJh");
        r.co2 = running.nonNegative(i, 4, "co2_gh");
        r.nox = running.nonNegative(i, 5, "nox_gh");
        r.co = running.nonNegative(i, 6, "co_gh");
        r.thc = running.nonNegative(i, 7, "thc_gh");
        r.pm25 = running.nonNegative(i, 8, "pm25_gh");
        // the fuel burned, already converted with the content and density of each fuel actually burned (see datadir.py)
        r.fuel = running.nonNegative(i, 9, "fuel_gh");
        // an empty volume means "no density" (CNG), never 0
        r.hasVolume = !running.rows[i][10].empty();
        if (r.hasVolume) {
            r.fuelVolume = running.nonNegative(i, 10, "fuel_mlh");
        }
    }
    // the start tables are optional (a data directory written before start exhaust has none); a start booked without
    // them is an error (bookStart)
    const bool haveStarts = FileHelpers::isReadable(dir + "/starts.csv");
    if (haveStarts) {
        const Table starts = readTable(dir, "starts.csv", {"class", "condition", "opMode", "energy_kJ", "co2_g", "nox_g", "co_g", "thc_g", "pm25_g", "fuel_g", "fuel_ml"});
        for (size_t i = 0; i < starts.rows.size(); i++) {
            const auto it = data.find(starts.rows[i][0]);
            if (it == data.end()) {
                throw starts.error(i, TLF("class '%' has no row in physics.csv", starts.rows[i][0]));
            }
            const int mode = starts.integer(i, 2);
            if (mode < FIRST_START_MODE || mode >= FIRST_START_MODE + NUM_START_MODES) {
                throw starts.error(i, TLF("unknown start operating mode %", toString(mode)));
            }
            Rates& r = it->second.starts[starts.integer(i, 1)][mode - FIRST_START_MODE];
            r.present = true;
            r.energy = starts.nonNegative(i, 3, "energy_kJ");
            r.co2 = starts.nonNegative(i, 4, "co2_g");
            r.nox = starts.nonNegative(i, 5, "nox_g");
            r.co = starts.nonNegative(i, 6, "co_g");
            r.thc = starts.nonNegative(i, 7, "thc_g");
            r.pm25 = starts.nonNegative(i, 8, "pm25_g");
            r.fuel = starts.nonNegative(i, 9, "fuel_g");
            r.hasVolume = !starts.rows[i][10].empty();
            if (r.hasVolume) {
                r.fuelVolume = starts.nonNegative(i, 10, "fuel_ml");
            }
        }
    }
    const bool haveSoak = FileHelpers::isReadable(dir + "/soak.csv");
    std::map<std::pair<int, int>, std::array<double, NUM_START_MODES> > soak;
    if (haveSoak) {
        const Table soakTable = readTable(dir, "soak.csv", {"sourceType", "hour", "opMode", "fraction"});
        for (size_t i = 0; i < soakTable.rows.size(); i++) {
            const int hour = soakTable.integer(i, 1);
            if (hour < 0 || hour > 23) {
                throw soakTable.error(i, TLF("hour % is out of range", toString(hour)));
            }
            const int mode = soakTable.integer(i, 2);
            if (mode < FIRST_START_MODE || mode >= FIRST_START_MODE + NUM_START_MODES) {
                throw soakTable.error(i, TLF("unknown start operating mode %", toString(mode)));
            }
            const auto key = std::make_pair(soakTable.integer(i, 0), hour);
            if (soak.count(key) == 0) {
                soak[key].fill(0.);
            }
            soak[key][mode - FIRST_START_MODE] = soakTable.nonNegative(i, 3, "fraction");
        }
    }
    // the wear tables are optional (a data directory written before brake and tire wear has none); the options that
    // need them are an error at the class lookup (getClassByName)
    const bool haveWear = FileHelpers::isReadable(dir + "/wear.csv");
    if (haveWear) {
        const Table wear = readTable(dir, "wear.csv", {"class", "condition", "process", "opMode", "pm25_gh"});
        for (size_t i = 0; i < wear.rows.size(); i++) {
            const auto it = data.find(wear.rows[i][0]);
            if (it == data.end()) {
                throw wear.error(i, TLF("class '%' has no row in physics.csv", wear.rows[i][0]));
            }
            const std::string& process = wear.rows[i][2];
            const int mode = wear.integer(i, 3);
            int index;
            if (process == "brake" && mode >= 0 && mode < NUM_MODES) {
                index = mode;
            } else if (process == "brake" && mode == MOVESOpMode::STOPPED) {
                index = BRAKE_STOPPED;
            } else if (process == "tire" && mode >= FIRST_TIRE_MODE && mode <= LAST_TIRE_MODE) {
                index = FIRST_TIRE + mode - FIRST_TIRE_MODE;
            } else {
                throw wear.error(i, TLF("unknown process '%' or operating mode %", process, toString(mode)));
            }
            auto ins = it->second.wear.emplace(wear.integer(i, 1), std::array<double, NUM_WEAR>());
            if (ins.second) {
                ins.first->second.fill(std::numeric_limits<double>::quiet_NaN());
            }
            ins.first->second[index] = wear.nonNegative(i, 4, "pm25_gh");
        }
    }
    const bool havePM10 = FileHelpers::isReadable(dir + "/pm10.csv");
    if (havePM10) {
        // the hotelling columns are written since hotelling, empty for a class that does not hotel
        const std::vector<std::string> hotellingColumns = {"hotelling_200", "hotelling_201", "hotelling_203"};
        const Table pm10 = readTable(dir, "pm10.csv", {"class", "exhaust_running", "exhaust_start", "brake", "tire"}, hotellingColumns);
        const std::vector<std::string> columns = {"exhaust_running", "exhaust_start", "brake", "tire"};
        for (size_t i = 0; i < pm10.rows.size(); i++) {
            const auto it = data.find(pm10.rows[i][0]);
            if (it == data.end()) {
                throw pm10.error(i, TLF("class '%' has no row in physics.csv", pm10.rows[i][0]));
            }
            it->second.hasPM10 = true;
            for (int j = 0; j < 4; j++) {
                it->second.pm10[j] = pm10.nonNegative(i, j + 1, columns[j]);
            }
            const std::vector<std::string>& row = pm10.rows[i];
            if (pm10.hasOptional && !(row[5].empty() && row[6].empty() && row[7].empty())) {
                it->second.hasHotellingPM10 = true;
                for (int j = 0; j < NUM_HOTELLING_MODES; j++) {
                    it->second.hotellingPM10[j] = pm10.nonNegative(i, j + 5, hotellingColumns[j]);
                }
            }
        }
    }
    // the hotelling tables are optional (a data directory written before hotelling has none); a hotelling stop without
    // them is an error (updateState)
    const bool haveHotelling = FileHelpers::isReadable(dir + "/hotelling.csv") && FileHelpers::isReadable(dir + "/hotelling_mix.csv");
    if (haveHotelling) {
        const Table hotelling = readTable(dir, "hotelling.csv", {"class", "condition", "opMode", "energy_kJh", "co2_gh", "nox_gh", "co_gh", "thc_gh", "pm25_gh", "fuel_gh", "fuel_mlh"});
        for (size_t i = 0; i < hotelling.rows.size(); i++) {
            const auto it = data.find(hotelling.rows[i][0]);
            if (it == data.end()) {
                throw hotelling.error(i, TLF("class '%' has no row in physics.csv", hotelling.rows[i][0]));
            }
            const int mode = hotelling.integer(i, 2);
            const int index = (int)(std::find(std::begin(HOTELLING_MODES), std::end(HOTELLING_MODES), mode) - std::begin(HOTELLING_MODES));
            if (index == NUM_HOTELLING_MODES) {
                throw hotelling.error(i, TLF("unknown hotelling operating mode %", toString(mode)));
            }
            Rates& r = it->second.hotelling[hotelling.integer(i, 1)][index];
            r.present = true;
            r.energy = hotelling.nonNegative(i, 3, "energy_kJh");
            r.co2 = hotelling.nonNegative(i, 4, "co2_gh");
            r.nox = hotelling.nonNegative(i, 5, "nox_gh");
            r.co = hotelling.nonNegative(i, 6, "co_gh");
            r.thc = hotelling.nonNegative(i, 7, "thc_gh");
            r.pm25 = hotelling.nonNegative(i, 8, "pm25_gh");
            r.fuel = hotelling.nonNegative(i, 9, "fuel_gh");
            r.hasVolume = !hotelling.rows[i][10].empty();
            if (r.hasVolume) {
                r.fuelVolume = hotelling.nonNegative(i, 10, "fuel_mlh");
            }
        }
        const Table mix = readTable(dir, "hotelling_mix.csv", {"class", "opMode", "fraction"});
        std::map<std::string, double> mixSum;
        for (size_t i = 0; i < mix.rows.size(); i++) {
            const auto it = data.find(mix.rows[i][0]);
            if (it == data.end()) {
                throw mix.error(i, TLF("class '%' has no row in physics.csv", mix.rows[i][0]));
            }
            const int mode = mix.integer(i, 1);
            const int index = (int)(std::find(std::begin(HOTELLING_MODES), std::end(HOTELLING_MODES), mode) - std::begin(HOTELLING_MODES));
            if (index == NUM_HOTELLING_MODES && mode != HOTELLING_OFF) {
                throw mix.error(i, TLF("unknown hotelling operating mode %", toString(mode)));
            }
            const double fraction = mix.nonNegative(i, 2, "fraction");
            it->second.hotels = true;
            if (index < NUM_HOTELLING_MODES) {
                it->second.hotellingMix[index] = fraction;
            }
            mixSum[mix.rows[i][0]] += fraction;
        }
        // the fractions of an hour: engine off (204) makes up what the others leave, so only an excess is wrong
        for (size_t i = 0; i < mix.rows.size(); i++) {
            if (mixSum[mix.rows[i][0]] > 1. + 1e-9) {
                throw mix.error(i, TLF("the fractions of class '%' sum to %, over 1", mix.rows[i][0], toString(mixSum[mix.rows[i][0]])));
            }
        }
    }
    // classes without any running rows are not classes (physics and fuel list the same classes)
    for (auto it = data.begin(); it != data.end();) {
        it = it->second.rates.empty() ? data.erase(it) : std::next(it);
    }
    // nothing above changed the helper, so a data directory that fails to load leaves the previous one in place; the
    // classes of the previous one are forgotten (a simulation that is reloaded creates its vehicle types again)
    for (const auto& c : myClasses) {
        myEmissionClassStrings.remove(myEmissionClassStrings.getString(c.first), c.first);
    }
    myClasses.clear();
    myIndex = MOVES_BASE;
    myData = std::move(data);
    myHourCondition = hourCondition;
    myUniformCondition = std::count(hourCondition.begin(), hourCondition.end(), hourCondition[0]) == 24;
    myHaveStarts = haveStarts;
    myHaveSoak = haveSoak;
    myHaveWear = haveWear;
    myHavePM10 = havePM10;
    myHaveHotelling = haveHotelling;
    mySoak = std::move(soak);
    myDir = dir;
    WRITE_MESSAGEF(TL("Loaded MOVES data from '%' (moves_version %, db_name %, county %, year %, month %)."),
                   dir, meta["moves_version"], meta["db_name"], meta["county"], meta["year"], meta["month"]);
}


SUMOEmissionClass
HelpersMOVES::getClassByName(const std::string& eClass, const SUMOVehicleClass /* vc */) {
    const OptionsCont& oc = OptionsCont::getOptions();
    myVolumetricFuel = oc.exists("emissions.volumetric-fuel") && oc.getBool("emissions.volumetric-fuel");
    // The options are read on every lookup: a simulation that is loaded again in the same process (traci.load,
    // libsumo.load) may have other ones. A different data directory replaces the loaded one (and the classes of the
    // old one), and the time offset is always the current option's.
    myTimeOffset = oc.exists("moves-time-offset") ? oc.getFloat("moves-time-offset") : 0.;
    std::string dir = oc.exists("moves-path") ? oc.getString("moves-path") : "";
    const char* const home = getenv("SUMO_HOME");
    if (dir.empty() && home != nullptr && home[0] != '\0') {
        // as for PHEMlight5, the data that ships with SUMO is the default
        const std::string shipped = std::string(home) + "/data/emissions/MOVES";
        try {
            if (FileHelpers::isDirectory(shipped)) {
                dir = shipped;
            }
        } catch (const ProcessError&) {
            // isDirectory throws for a path that does not exist: there is no shipped data, the error below applies
        }
    }
    if (dir.empty()) {
        // the reason is written as an error because a vType's lookup failure is reported only as an unknown emission
        // class (SUMOVehicleParserHelper). The ProcessError() thrown after it carries the default text "Process Error",
        // which sumo, emissionsMap and emissionsDrivingCycle skip when printing, so the reason is not printed twice. A
        // TraCI/libsumo setEmissionClass caller sees "Process Error" with the reason in the error log (accepted trade-off).
        WRITE_ERROR(TLF("Cannot load MOVES class '%': no MOVES data directory is given, set option --moves-path or provide $SUMO_HOME/data/emissions/MOVES.", eClass));
        throw ProcessError();
    }
    if (dir != myDir) {
        try {
            load(dir);
        } catch (const ProcessError& e) {
            WRITE_ERROR(e.what());
            throw ProcessError();
        }
    }
    // the options are checked here, at the first class lookup (load time); the reason is written as an error because a
    // vType's lookup failure is reported only as an unknown emission class (SUMOVehicleParserHelper)
    const std::string pm = oc.exists("moves-pm") ? oc.getString("moves-pm") : "exhaust";
    if (pm == "exhaust") {
        myPMComposition = PMComposition::EXHAUST;
    } else if (pm == "brake") {
        myPMComposition = PMComposition::BRAKE;
    } else if (pm == "tire") {
        myPMComposition = PMComposition::TIRE;
    } else if (pm == "total") {
        myPMComposition = PMComposition::TOTAL;
    } else {
        WRITE_ERROR(TLF("Invalid value '%' for option moves-pm: use exhaust, brake, tire or total.", pm));
        throw ProcessError();
    }
    const double size = oc.exists("moves-pm-size") ? oc.getFloat("moves-pm-size") : 2.5;
    if (size != 2.5 && size != 10.) {
        WRITE_ERROR(TLF("Invalid value '%' for option moves-pm-size: use 2.5 or 10.", oc.getValueString("moves-pm-size")));
        throw ProcessError();
    }
    myPM10 = size == 10.;
    const double threshold = oc.exists("moves-hotelling-threshold") ? oc.getFloat("moves-hotelling-threshold") : 3600.;
    if (!std::isfinite(threshold) || threshold < 0.) {
        WRITE_ERROR(TLF("Invalid value '%' for option moves-hotelling-threshold: use a number of seconds that is not negative.", oc.getValueString("moves-hotelling-threshold")));
        throw ProcessError();
    }
    myHotellingThreshold = threshold;
    if (myPMComposition != PMComposition::EXHAUST && !myHaveWear) {
        WRITE_ERROR(TLF("The option moves-pm % needs brake and tire wear rates, but the MOVES data directory '%' has no wear.csv (write it again with tools/emissions/moves/importer.py).", pm, myDir));
        throw ProcessError();
    }
    if (myPM10 && !myHavePM10) {
        WRITE_ERROR(TLF("The option moves-pm-size 10 needs PM10 ratios, but the MOVES data directory '%' has no pm10.csv (write it again with tools/emissions/moves/importer.py).", myDir));
        throw ProcessError();
    }
    if (myEmissionClassStrings.hasString(eClass)) {
        return myEmissionClassStrings.get(eClass);
    }
    // the errors of the class itself are written the same way as those of the options (see above)
    const auto it = myData.find(eClass);
    if (it == myData.end()) {
        WRITE_ERROR(TLF("Unknown MOVES class '%' in '%'.", eClass, myDir));
        throw ProcessError();
    }
    ClassData& cd = it->second;
    // the class name is sourceType_regClass_fuelType_engTech_modelYear
    const std::vector<std::string> parts = StringTokenizer(eClass, "_").getVector();
    try {
        if (parts.size() != 5) {
            throw NumberFormatException("");
        }
        cd.sourceType = StringUtils::toInt(parts[0]);
        cd.regClass = StringUtils::toInt(parts[1]);
        cd.fuelType = StringUtils::toInt(parts[2]);
    } catch (const ProcessError&) {
        WRITE_ERROR(TLF("MOVES class '%' in '%' is not named <sourceType>_<regClass>_<fuelType>_<engTech>_<modelYear>.", eClass, myDir));
        throw ProcessError();
    }
    // every condition the hours map to needs every running mode, so a gap fails here and not in the middle of a run
    for (const int condition : std::set<int>(myHourCondition.begin(), myHourCondition.end())) {
        const auto cit = cd.rates.find(condition);
        if (cit == cd.rates.end()) {
            WRITE_ERROR(TLF("MOVES class '%' in '%' has no running rates for condition %.", eClass, myDir, toString(condition)));
            throw ProcessError();
        }
        for (const int mode : RUNNING_MODES) {
            if (!cit->second[mode].present) {
                WRITE_ERROR(TLF("MOVES class '%' in '%' has no running rates for opMode % (condition %).", eClass, myDir, toString(mode), toString(condition)));
                throw ProcessError();
            }
        }
        if (myHaveWear) {
            // every brake mode a step can have (the running ones and 501) and every tire band
            const auto wit = cd.wear.find(condition);
            for (int i = 0; i < NUM_WEAR; i++) {
                const bool running = i < NUM_MODES && std::find(std::begin(RUNNING_MODES), std::end(RUNNING_MODES), i) != std::end(RUNNING_MODES);
                if ((running || i >= BRAKE_STOPPED) && (wit == cd.wear.end() || std::isnan(wit->second[i]))) {
                    int opMode = i;
                    if (i == BRAKE_STOPPED) {
                        opMode = MOVESOpMode::STOPPED;
                    } else if (i >= FIRST_TIRE) {
                        opMode = FIRST_TIRE_MODE + i - FIRST_TIRE;
                    }
                    WRITE_ERROR(TLF("MOVES class '%' in '%/wear.csv' has no % wear rate for opMode % (condition %).", eClass, myDir, (i < FIRST_TIRE ? "brake" : "tire"), toString(opMode), toString(condition)));
                    throw ProcessError();
                }
            }
        }
    }
    if (myHavePM10 && !cd.hasPM10) {
        WRITE_ERROR(TLF("MOVES class '%' has no row in '%/pm10.csv'.", eClass, myDir));
        throw ProcessError();
    }
    if (cd.hotels) {
        // every condition the hours map to needs the rates of every hotelling mode
        for (const int condition : std::set<int>(myHourCondition.begin(), myHourCondition.end())) {
            const auto hit = cd.hotelling.find(condition);
            for (int i = 0; i < NUM_HOTELLING_MODES; i++) {
                if (hit == cd.hotelling.end() || !hit->second[i].present) {
                    WRITE_ERROR(TLF("MOVES class '%' in '%/hotelling.csv' has no hotelling rates for opMode % (condition %).", eClass, myDir, toString(HOTELLING_MODES[i]), toString(condition)));
                    throw ProcessError();
                }
            }
        }
        if (myPM10 && !cd.hasHotellingPM10) {
            WRITE_ERROR(TLF("The option moves-pm-size 10 needs the hotelling PM10 ratios of MOVES class '%', but '%/pm10.csv' has none (write it again with tools/emissions/moves/importer.py).", eClass, myDir));
            throw ProcessError();
        }
    }
    // the class number shares the low 16 bits with HEAVY_BIT
    const int heavyBit = PollutantsInterface::HEAVY_BIT;
    if (myIndex - MOVES_BASE >= heavyBit) {
        WRITE_ERROR(TLF("Cannot register MOVES class '%': more than % classes.", eClass, toString(heavyBit)));
        throw ProcessError();
    }
    int index = myIndex++;
    if (cd.regClass >= FIRST_HEAVY_REG_CLASS) {
        index |= heavyBit;
    }
    myEmissionClassStrings.insert(eClass, index);
    myClasses[index] = &cd;
    return index;
}


std::string
HelpersMOVES::getFuel(const SUMOEmissionClass c) const {
    switch (myClasses.at(c)->fuelType) {
        case ELECTRICITY:
            return "Electricity";
        case 2:
            return "Diesel";
        case 3:
            return "CNG";
        default:
            // gasoline, and E85 flex-fuel (fuel 5), which burns mostly gasoline and has no Amitran fuel of its own
            return "Gasoline";
    }
}


std::string
HelpersMOVES::getAmitranVehicleClass(const SUMOEmissionClass c) const {
    // the mapping is documented at the declaration and follows VCLASS of tools/emissions/moves/fleet.py
    switch (myClasses.at(c)->sourceType) {
        case 11:
            return "Motorcycle";
        case 32:
            return "Delivery";
        case 41:
        case 42:
            return "UrbanBus";
        case 43:
            return "Coach";
        case 61:
        case 62:
            return "Trailer";
        case 21:
        case 31:
            return "Passenger";
        default:
            // refuse hauler, single unit and combination trucks (5x) and the motor home
            return "Truck";
    }
}


const HelpersMOVES::Rates&
HelpersMOVES::getRates(const ClassData& cd, const int condition, const int mode) const {
    const auto cit = cd.rates.find(condition);
    if (cit == cd.rates.end()) {
        throw InvalidArgument(TLF("No MOVES running rates for condition % in '%'.", toString(condition), myDir));
    }
    // 501 (stopped) has no running-exhaust row: it is idle
    const int m = MOVESOpMode::exhaustMode(mode);
    const Rates& r = cit->second[m];
    if (!r.present) {
        throw InvalidArgument(TLF("No MOVES running rates for opMode % (condition %) in '%'.", toString(m), toString(condition), myDir));
    }
    return r;
}


int
HelpersMOVES::hourAt(const SUMOTime t) const {
    const long long hour = (long long)std::floor((STEPS2TIME(t) + myTimeOffset) / SECONDS_PER_HOUR);
    return (int)(((hour % 24) + 24) % 24);
}


int
HelpersMOVES::conditionAt(const SUMOTime t) const {
    return myHourCondition[hourAt(t)];
}


void
HelpersMOVES::bookStart(const SUMOEmissionClass c, OpModeState& st, const SUMOTime t, const SUMOTime first,
                        const double soakMinutes) const {
    const ClassData& cd = *myClasses.at(c);
    const std::string& name = myEmissionClassStrings.getString(c);
    if (!myHaveStarts) {
        throw ProcessError(TLF("Cannot book a start of MOVES class '%': the data directory '%' has no starts.csv (write it again with tools/emissions/moves/importer.py).", name, myDir));
    }
    const int condition = conditionAt(t);
    const auto cit = cd.starts.find(condition);
    if (cit == cd.starts.end()) {
        throw ProcessError(TLF("MOVES class '%' has no start rates for condition % in '%/starts.csv'.", name, toString(condition), myDir));
    }
    std::array<double, NUM_START_MODES> fraction;
    fraction.fill(0.);
    if (soakMinutes >= 0.) {
        const int index = (int)(std::upper_bound(std::begin(SOAK_BOUNDS), std::end(SOAK_BOUNDS), soakMinutes) - std::begin(SOAK_BOUNDS));
        fraction[index] = 1.;
    } else {
        if (!myHaveSoak) {
            throw ProcessError(TLF("Cannot book a start of MOVES class '%' without a soak time: the data directory '%' has no soak.csv (write it again with tools/emissions/moves/importer.py).", name, myDir));
        }
        const int hour = hourAt(t);
        const auto sit = mySoak.find(std::make_pair(cd.sourceType, hour));
        if (sit == mySoak.end()) {
            throw ProcessError(TLF("No soak distribution for MOVES source type % and hour % in '%/soak.csv'.", toString(cd.sourceType), toString(hour), myDir));
        }
        fraction = sit->second;
    }
    // the start is the soak distribution's mix of the start rates (one mode with fraction 1 for a known soak time)
    Rates start;
    start.present = true;
    start.hasVolume = true;
    for (int i = 0; i < NUM_START_MODES; i++) {
        const double f = fraction[i];
        if (f == 0.) {
            continue;
        }
        const Rates& r = cit->second[i];
        if (!r.present) {
            throw ProcessError(TLF("MOVES class '%' has no start rates for opMode % (condition %) in '%/starts.csv'.", name, toString(FIRST_START_MODE + i), toString(condition), myDir));
        }
        start.energy += f * r.energy;
        start.co2 += f * r.co2;
        start.nox += f * r.nox;
        start.co += f * r.co;
        start.thc += f * r.thc;
        start.pm25 += f * r.pm25;
        start.fuel += f * r.fuel;
        start.hasVolume = start.hasVolume && r.hasVolume;
        start.fuelVolume += f * r.fuelVolume;
    }
    st.start = start;
    st.startSecond = (long long)std::ceil(first / 1000.);
}


void
HelpersMOVES::updateState(const SUMOEmissionClass c, EnergyParams* param, const SUMOTime t, const SUMOTime sampleTime,
                          const double v, const double slope) const {
    if (param == nullptr) {
        return;
    }
    if (DELTA_T > 1000) {
        // steps above 1 s have their own, more specific warning (they never divide a second either)
        if (!myWarnedCoarseStep.exchange(true)) {
            WRITE_WARNINGF(TL("MOVES operating modes are approximate at step lengths above 1 s (step length % s): they are sampled once per step."), toString(STEPS2TIME(DELTA_T)));
        }
    } else if (DELTA_T <= 0 || 1000 % DELTA_T != 0) {
        if (!myWarnedStepLength.exchange(true)) {
            WRITE_WARNINGF(TL("The step length of % s does not divide one second: MOVES operating modes are sampled from the first state at or after each whole second."), toString(STEPS2TIME(DELTA_T)));
        }
    }
    const ClassData& cd = *myClasses.at(c);
    OpModeState* st = dynamic_cast<OpModeState*>(param->getModelState());
    if (st == nullptr) {
        st = new OpModeState();
        param->setModelState(std::unique_ptr<EnergyParams::ModelState>(st));
    } else if (st->started && t == st->lastCallTime) {
        // the step was already sampled (no second sample, and the gap between the calls stays the step's)
        return;
    }
    if (!param->isOff()) {
        if (st->offSince >= 0) {
            // the engine is on again after SUMO switched it off for a stop: a start after the measured soak
            bookStart(c, *st, t, t, STEPS2TIME(t - st->offSince) / 60.);
        }
        st->offSince = -1;
    } else if (st->offSince < 0) {
        if (!myHaveHotelling && cd.sourceType == HOTELLING_SOURCE_TYPE && param->getStopDuration() >= myHotellingThreshold) {
            // without the hotelling tables it is unknown whether the truck hotels: which fuels have a mix is in them
            throw ProcessError(TLF("Cannot decide whether MOVES class '%' hotels at a stop of % s: the data directory '%' has no hotelling.csv and hotelling_mix.csv, so every class of source type 62 is refused at such a stop, whatever its fuel (write it again with tools/emissions/moves/importer.py, or keep every stop engine off with --moves-hotelling-threshold 1e9).", myEmissionClassStrings.getString(c), toString(param->getStopDuration()), myDir));
        }
        // the period began in the first step after the last call: this one for a lane stop, the first parked step
        // for a vehicle that was parked off the road (no calls while parked)
        st->offSince = st->started ? st->lastCallTime + DELTA_T : t;
        if (st->offSince < t && isHotelling(cd, param)) {
            // a parking off the road: no consumer asked the model since offSince (for a lane stop offSince is t)
            bookParked(c, *st, st->offSince, t);
        }
    }
    // the second the sample belongs to is that of the state (v, slope), not of the step that moves away from it
    const long long second = (long long)std::floor(sampleTime / 1000.);
    const bool wholeSecond = sampleTime % 1000 == 0;
    // the spacing of the calls is the step length, or the gap the vehicle's previous two calls had if that is larger
    // (emissionsDrivingCycle never sets the step length, its trajectory rows have their own spacing). A gap that
    // cleared the history is the spacing only if the next gap confirms it (a slow trajectory's rows); after an
    // absence (a teleport, a parking) a shorter gap is judged by the step length alone
    const SUMOTime gap = t - st->lastCallTime;
    const SUMOTime spacing = st->lastCallGapReset && gap < st->lastCallGap - 500 ? 0 : st->lastCallGap;
    const SUMOTime limit = MAX2((SUMOTime)1500, MAX2(DELTA_T, spacing) + 500);
    bool reset = false;
    if (st->started && st->numSamples > 0) {
        if (gap > limit) {
            st->started = false;   // a teleport or a long absence: the history is not the vehicle's
            reset = true;
        } else if (gap > 1000 && DELTA_T <= 1000 && !myWarnedSparseRows.exchange(true)) {
            WRITE_WARNING(TL("MOVES operating modes are approximate for rows more than 1 s apart: they are sampled once per row."));
        }
    }
    if (st->numSamples > 0) {
        st->lastCallGap = gap;
        st->lastCallGapReset = reset;
    }
    st->lastCallTime = t;
    if (!st->started) {
        st->started = true;
        st->numSamples = 0;
        // a second that was already running when the vehicle appeared is not sampled
        st->lastSecond = wholeSecond ? second - 1 : second;
    }
    st->condition = conditionAt(t);
    const double speed = MAX2(0., v) / MOVESOpMode::MPH;
    const double slopeRad = DEG2RAD(slope);
    if (second > st->lastSecond) {
        for (int i = (int)st->samples.size() - 1; i > 0; i--) {
            st->samples[i] = st->samples[i - 1];
        }
        st->samples[0].speed = speed;
        st->samples[0].slope = slopeRad;
        st->numSamples = MIN2(st->numSamples + 1, (int)st->samples.size());
        st->lastSecond = second;
        // At of sample j is its speed change from the sample before plus the grade term; 0 without an earlier sample
        double at[3] = {0., 0., 0.};
        for (int j = 0; j < 3; j++) {
            if (j + 1 < st->numSamples) {
                at[j] = st->samples[j].speed - st->samples[j + 1].speed + MOVESOpMode::gradeTerm(st->samples[j].slope);
            }
        }
        const double dv = st->numSamples > 1 ? st->samples[0].speed - st->samples[1].speed : 0.;
        st->mode = MOVESOpMode::assign(speed, dv, at[0], at[1], at[2], slopeRad, cd.physics);
        st->tireMode = MOVESOpMode::tireMode(speed);
    } else if (st->numSamples == 0) {
        // before the first whole second: the mode of the current speed without any change
        st->mode = MOVESOpMode::assign(speed, 0., 0., 0., 0., slopeRad, cd.physics);
        st->tireMode = MOVESOpMode::tireMode(speed);
    }
}


void
HelpersMOVES::initState(const SUMOEmissionClass c, EnergyParams* param, const SUMOTime t, const double v,
                        const double slope) const {
    if (param == nullptr) {
        return;
    }
    OpModeState* st = dynamic_cast<OpModeState*>(param->getModelState());
    if (st == nullptr) {
        st = new OpModeState();
        param->setModelState(std::unique_ptr<EnergyParams::ModelState>(st));
    }
    if (!st->started) {
        // the mode updateState gives before the first sample; started stays false, so that updateState still
        // starts the history (and decides whether the current second is sampled) as without this call
        const double slopeRad = DEG2RAD(slope);
        const double speed = MAX2(0., v) / MOVESOpMode::MPH;
        st->mode = MOVESOpMode::assign(speed, 0., 0., 0., 0., slopeRad, myClasses.at(c)->physics);
        st->tireMode = MOVESOpMode::tireMode(speed);
        st->condition = conditionAt(t);
    }
    if (!st->departureDone) {
        st->departureDone = true;
        const std::string start = param->getVehicleParameter("moves.start", "false");
        const std::string soak = param->getVehicleParameter("moves.soak", "");
        bool marked;
        try {
            marked = StringUtils::toBool(start);
        } catch (const ProcessError&) {
            throw ProcessError(TLF("The parameter moves.start must be true or false, found '%'.", start));
        }
        if (!marked) {
            if (!soak.empty() && !myWarnedSoakWithoutStart.exchange(true)) {
                WRITE_WARNING(TL("The parameter moves.soak is ignored without moves.start=true: such a departure books no start."));
            }
            return;
        }
        double minutes = -1.;
        if (!soak.empty()) {
            try {
                minutes = StringUtils::toDouble(soak);
            } catch (const ProcessError&) {
                minutes = -1.;
            }
            if (!(minutes >= 0.)) {
                throw ProcessError(TLF("The parameter moves.soak must be a number of minutes that is not negative, found '%'.", soak));
            }
        }
        // the insertion step has no device or mean-data update: the start goes to the second at or after the next step
        bookStart(c, *st, t, t + DELTA_T, minutes);
    }
}


const HelpersMOVES::OpModeState*
HelpersMOVES::stateOf(const EnergyParams* param) const {
    return param == nullptr ? nullptr : dynamic_cast<const OpModeState*>(param->getModelState());
}


void
HelpersMOVES::currentModes(const ClassData& cd, const double v, const double a, const double slope,
                           const OpModeState* st, int& mode, int& tireMode, int& condition) const {
    if (st != nullptr) {
        mode = st->mode;
        tireMode = st->tireMode;
        condition = st->condition;
    } else {
        // stateless: dv is a over one second, there is no history and the condition is the one of hour 0
        const double speed = MAX2(0., v) / MOVESOpMode::MPH;
        mode = MOVESOpMode::assignStateless(speed, a / MOVESOpMode::MPH, DEG2RAD(slope), cd.physics);
        tireMode = MOVESOpMode::tireMode(speed);
        condition = myHourCondition[0];
        if (!myUniformCondition && !myWarnedStateless.exchange(true)) {
            WRITE_WARNING(TL("Stateless MOVES emissions (routing, emissionsMap, mesoscopic) use the hour-0 condition, but the hours of the day map to different conditions."));
        }
    }
}


double
HelpersMOVES::exhaust(const SUMOEmissionClass c, const ClassData& cd, const PollutantsInterface::EmissionType e,
                      const int mode, const int condition, const OpModeState* st, const double runningFactor,
                      const double startFactor) const {
    double result = emission(c, cd, e, getRates(cd, condition, mode), SECONDS_PER_HOUR) * runningFactor;
    if (st != nullptr && st->start.present) {
        // the steps of the start second sum to one start (each step of a dividing length gets it all)
        const double share = secondShare(*st, st->startSecond);
        if (share > 0.) {
            result += emission(c, cd, e, st->start, 1.) * share * startFactor;
        }
    }
    return result;
}


double
HelpersMOVES::secondShare(const OpModeState& st, const long long second) const {
    // the step [lastCallTime, lastCallTime + DELTA_T) carries the share of the second it overlaps
    const SUMOTime overlap = MIN2(st.lastCallTime + DELTA_T, (SUMOTime)(second + 1) * 1000)
                             - MAX2(st.lastCallTime, (SUMOTime)second * 1000);
    return overlap > 0 ? (double)overlap / (double)DELTA_T : 0.;
}


double
HelpersMOVES::parkedShare(const OpModeState* st, const PollutantsInterface::EmissionType e, const bool pmComponent) const {
    if (st == nullptr || !st->parkedPresent) {
        return 0.;
    }
    // a mass spread over one second is that mass per second there
    return (pmComponent ? st->parkedPM : st->parked[e]) * secondShare(*st, st->parkedSecond);
}


void
HelpersMOVES::bookParked(const SUMOEmissionClass c, OpModeState& st, const SUMOTime from, const SUMOTime to) const {
    const ClassData& cd = *myClasses.at(c);
    st.parked.fill(0.);
    st.parkedPM = 0.;
    for (SUMOTime begin = from; begin < to;) {
        // the part up to the end of begin's hour of the day (the hour of hourAt), at most to
        const double hourEnd = (std::floor((STEPS2TIME(begin) + myTimeOffset) / SECONDS_PER_HOUR) + 1.) * SECONDS_PER_HOUR - myTimeOffset;
        const SUMOTime end = MIN2(to, MAX2(begin + 1, (SUMOTime)std::ceil(hourEnd * 1000.)));
        const int condition = conditionAt(begin);
        const double seconds = STEPS2TIME(end - begin);
        for (int e = 0; e <= PollutantsInterface::ELEC; e++) {
            st.parked[e] += hotelling(c, cd, (PollutantsInterface::EmissionType)e, condition, false) * seconds;
        }
        st.parkedPM += hotelling(c, cd, PollutantsInterface::PM_X, condition, myPM10) * seconds;
        begin = end;
    }
    st.parkedPresent = true;
    st.parkedSecond = (long long)std::ceil(to / 1000.);
}


HelpersMOVES::PMComponents
HelpersMOVES::getPMComponents(const SUMOEmissionClass c, const double v, const double a, const double slope,
                              const EnergyParams* param) const {
    const ClassData& cd = *myClasses.at(c);
    const OpModeState* const st = stateOf(param);
    int mode;
    int tireMode;
    int condition;
    currentModes(cd, v, a, slope, st, mode, tireMode, condition);
    PMComponents pm;
    if (param == nullptr || !param->isEngineOff()) {
        pm.exhaust = exhaust(c, cd, PollutantsInterface::PM_X, mode, condition, st, myPM10 ? cd.pm10[0] : 1.,
                             myPM10 ? cd.pm10[1] : 1.);
    } else if (isHotelling(cd, param)) {
        pm.exhaust = hotelling(c, cd, PollutantsInterface::PM_X, condition, myPM10);
    }
    if (param == nullptr || !param->isEngineOff() || isHotelling(cd, param)) {
        pm.exhaust += parkedShare(st, PollutantsInterface::PM_X, true);
    }
    // wear follows the motion: standing on the road has the stopped rates (501, 400), parked off the road none
    if (myHaveWear && (param == nullptr || !param->isParking())) {
        const std::array<double, NUM_WEAR>& w = cd.wear.at(condition);
        const double perSecond = 1000. / SECONDS_PER_HOUR;
        pm.brake = w[mode == MOVESOpMode::STOPPED ? BRAKE_STOPPED : mode] * perSecond * (myPM10 ? cd.pm10[2] : 1.);
        pm.tire = w[FIRST_TIRE + tireMode - FIRST_TIRE_MODE] * perSecond * (myPM10 ? cd.pm10[3] : 1.);
    }
    return pm;
}


std::vector<std::string>
HelpersMOVES::extraQuantityNames(const SUMOEmissionClass /* c */) const {
    if (!myHaveWear) {
        return std::vector<std::string>();
    }
    return {"PMx_exhaust", "PMx_brake", "PMx_tire"};
}


std::vector<double>
HelpersMOVES::computeExtra(const SUMOEmissionClass c, const double v, const double a, const double slope,
                           const EnergyParams* param) const {
    if (!myHaveWear) {
        return std::vector<double>();
    }
    const PMComponents pm = getPMComponents(c, v, a, slope, param);
    return {pm.exhaust, pm.brake, pm.tire};
}


double
HelpersMOVES::compute(const SUMOEmissionClass c, const PollutantsInterface::EmissionType e, const double v,
                      const double a, const double slope, const EnergyParams* param) const {
    if (e == PollutantsInterface::PM_X && (myPMComposition != PMComposition::EXHAUST || myPM10)) {
        const PMComponents pm = getPMComponents(c, v, a, slope, param);
        switch (myPMComposition) {
            case PMComposition::BRAKE:
                return pm.brake;
            case PMComposition::TIRE:
                return pm.tire;
            case PMComposition::TOTAL:
                return pm.exhaust + pm.brake + pm.tire;
            default:
                return pm.exhaust;
        }
    }
    const ClassData& cd = *myClasses.at(c);
    const bool hotels = param != nullptr && param->isEngineOff() && isHotelling(cd, param);
    if (param != nullptr && param->isEngineOff() && !hotels) {
        return 0.;
    }
    const OpModeState* const st = stateOf(param);
    int mode;
    int tireMode;
    int condition;
    currentModes(cd, v, a, slope, st, mode, tireMode, condition);
    return (hotels ? hotelling(c, cd, e, condition, false) : exhaust(c, cd, e, mode, condition, st, 1., 1.))
           + parkedShare(st, e, false);
}


bool
HelpersMOVES::isHotelling(const ClassData& cd, const EnergyParams* param) const {
    // the latched planned duration is that of the stop's begin, so the decision holds for the whole stop
    return cd.hotels && myHaveHotelling && param != nullptr && param->isOff() && param->getStopDuration() >= myHotellingThreshold;
}


double
HelpersMOVES::hotelling(const SUMOEmissionClass c, const ClassData& cd, const PollutantsInterface::EmissionType e,
                        const int condition, const bool pm10) const {
    // getClassByName checked that every condition of the hours has every hotelling mode
    const std::array<Rates, NUM_HOTELLING_MODES>& rates = cd.hotelling.at(condition);
    double result = 0.;
    for (int i = 0; i < NUM_HOTELLING_MODES; i++) {
        const double f = cd.hotellingMix[i];
        if (f == 0.) {
            continue;
        }
        if (e == PollutantsInterface::ELEC && i == SHORE_POWER) {
            // shore power is grid electricity drawn at the plug whatever the vehicle's fuel: kJ/h -> Wh/s
            result += f * rates[i].energy / 3.6 / SECONDS_PER_HOUR;
        } else {
            result += f * emission(c, cd, e, rates[i], SECONDS_PER_HOUR) * (pm10 && e == PollutantsInterface::PM_X ? cd.hotellingPM10[i] : 1.);
        }
    }
    return result;
}


double
HelpersMOVES::emission(const SUMOEmissionClass c, const ClassData& cd, const PollutantsInterface::EmissionType e,
                       const Rates& r, const double seconds) const {
    const bool electric = cd.fuelType == ELECTRICITY;
    // g per hour (running) or per start, spread over the given seconds -> mg/s
    const double perSecond = 1000. / seconds;
    switch (e) {
        case PollutantsInterface::CO2:
            return electric ? 0. : r.co2 * perSecond;
        case PollutantsInterface::CO:
            return r.co * perSecond;
        case PollutantsInterface::HC:
            return r.thc * perSecond;
        case PollutantsInterface::NO_X:
            return r.nox * perSecond;
        case PollutantsInterface::PM_X:
            return r.pm25 * perSecond;
        case PollutantsInterface::FUEL: {
            if (electric) {
                return 0.;
            }
            // the importer wrote the mass (g) and volume (ml) of the fuel burned, per hour or per start
            if (!myVolumetricFuel) {
                return r.fuel * perSecond;
            }
            if (!r.hasVolume) {
                if (!cd.warnedNoDensity.exchange(true)) {
                    WRITE_WARNINGF(TL("MOVES class '%' has no fuel density (CNG), volumetric fuel consumption is reported as 0."), myEmissionClassStrings.getString(c));
                }
                return 0.;
            }
            return r.fuelVolume / seconds;
        }
        case PollutantsInterface::ELEC:
            // kJ -> Wh, spread over the given seconds
            return electric ? r.energy / 3.6 / seconds : 0.;
    }
    return 0.;
}


/****************************************************************************/
