#!/usr/bin/env python3
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    importer.py
# @author  Justin Stewart
# @date    2026-11-20

"""
Import tool: reads EPA's MOVES default-database dump and writes the data directory the SUMO MOVES
emission model loads (see datadir.py for the files).

    importer.py --dump movesdb20260729.zip --county 26161 --year 2024 --month 5 --day-type weekday \\
        --conditions weather.csv --classes classes.txt --out datadir/

weather.csv has the columns hour,tempF,rh[,pressure_inhg] with every hour 0-23 once; --default-weather
replaces --conditions and takes the hourly temperature and relative humidity of the county's zone and the month
from the database itself (MOVES's default meteorology, barometric pressure as without the column). classes.txt lists
one class name (sourceType_regClass_fuelType_engTech_modelYear) per line; '#' starts a comment. --fleet
takes lines 'class,weight' instead and uses the class names only.

    importer.py --download-tag MOVES6.0.0 --download-dir dl/ --accept-epa-license ...

downloads EPA's default-database zip for that release tag into dl/ first and imports it. The download
comes from the EPA MOVES repository: pass --accept-epa-license once you have read the EPA's terms for it
(the repository's License.txt and https://www.epa.gov/moves).
"""
import argparse
import csv
import math
import os
import sys
import urllib.request
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from emissions.moves import datadir, movesdb  # noqa: E402
from emissions.moves.scenario import ClassKey, Condition, Scenario  # noqa: E402

# release tag -> zip name under database/Setup in EPA's repository
TAGS = {"MOVES6.0.0": "movesdb20260729.zip", "MOVES5.0.0": "movesdb20241112.zip",
        "MOVES5.0.1": "movesdb20241112.zip"}
REPO = "https://github.com/USEPA/EPA_MOVES_Model"
DAY_TYPES = {"weekday": 5, "weekend": 2}
# plausible weather, to catch a unit slip (Celsius for Fahrenheit, a fraction for a percent, kPa for inHg)
TEMP_F_RANGE = (-60.0, 130.0)
PRESSURE_INHG_RANGE = (15.0, 32.5)


class ImporterError(Exception):
    pass


def download(tag, dest_dir):
    """Fetch EPA's default-database zip for a release tag into dest_dir and return its path."""
    zipname = TAGS[tag]
    url = "%s/raw/%s/database/Setup/%s" % (REPO, tag, zipname)
    os.makedirs(dest_dir, exist_ok=True)
    final = os.path.join(dest_dir, zipname)
    part = final + ".part"
    with urllib.request.urlopen(url) as resp, open(part, "wb") as f:
        while True:
            block = resp.read(1 << 20)
            if not block:
                break
            f.write(block)
    os.replace(part, final)
    return final


def check_weather(path, hour, temp_f, rh, pressure):
    """Refuse weather that is not a finite, plausible number in the units the file documents."""
    where = "%s: hour %d" % (path, hour)
    for name, v in (("tempF", temp_f), ("rh", rh), ("pressure_inhg", pressure)):
        if v is not None and not math.isfinite(v):
            raise ImporterError("%s: %s %r is not a finite number" % (where, name, v))
    if not TEMP_F_RANGE[0] <= temp_f <= TEMP_F_RANGE[1]:
        raise ImporterError("%s: tempF %g is outside %g to %g (degrees Fahrenheit, not Celsius)"
                            % ((where, temp_f) + TEMP_F_RANGE))
    if not 0.0 <= rh <= 100.0:
        raise ImporterError("%s: rh %g is outside 0-100 (a percent, not a fraction)" % (where, rh))
    if pressure is not None and not PRESSURE_INHG_RANGE[0] <= pressure <= PRESSURE_INHG_RANGE[1]:
        raise ImporterError("%s: pressure_inhg %g is outside %g to %g (inches of mercury, not kPa or hPa)"
                            % ((where, pressure) + PRESSURE_INHG_RANGE))


def read_conditions(path):
    """Scenario conditions and the 24-entry hour map from a CSV; equal weather shares one condition."""
    with open(path, newline="") as f:
        rows = [r for r in csv.reader(f) if r and any(c.strip() for c in r)]
    if rows and not rows[0][0].strip().lstrip("-").isdigit():
        rows = rows[1:]   # header line
    by_hour = {}
    for r in rows:
        if len(r) not in (3, 4):
            raise ImporterError("%s: expected hour,tempF,rh[,pressure_inhg], got %r" % (path, r))
        try:
            hour = int(r[0])
            values = (float(r[1]), float(r[2]), float(r[3]) if len(r) == 4 and r[3].strip() else None)
        except ValueError:
            raise ImporterError("%s: not a number in %r" % (path, r)) from None
        if not 0 <= hour <= 23 or hour in by_hour:
            raise ImporterError("%s: hour %d is out of range 0-23 or repeated" % (path, hour))
        check_weather(path, hour, *values)
        by_hour[hour] = values
    return conditions_of(path, by_hour)


def conditions_of(where, by_hour):
    """Conditions and hour map from {hour: (tempF, rh, pressure_inhg or None)}; equal weather shares one condition."""
    if len(by_hour) != 24:
        missing = sorted(set(range(24)) - set(by_hour))
        raise ImporterError("%s: need all 24 hours (0-23), found %d; missing %s" % (where, len(by_hour), missing))
    if all(v[1] <= 1.0 for v in by_hour.values()):
        raise ImporterError("%s: every rh is 1 or less; rh is a percent (0-100), so a fraction such as 0.5 must be "
                            "written as 50" % where)
    ids, conditions, hour_map = {}, [], []
    for hour in range(24):
        if by_hour[hour] not in ids:
            ids[by_hour[hour]] = len(conditions)
            conditions.append(Condition(len(conditions), *by_hour[hour]))
        hour_map.append(ids[by_hour[hour]])
    return conditions, hour_map


def default_conditions(db, county, month):
    """Conditions and hour map from the default meteorology (zonemonthhour) of the county's zone; MOVES hourID 1 is
    hour 0. The barometric pressure is left empty, as in a CSV without that column."""
    zones = {r["zoneID"] for r in db.rows("zone") if r["countyID"] == county}
    rows = [r for r in db.rows("zonemonthhour") if r["monthID"] == month and r["zoneID"] in zones]
    if not rows:
        raise ImporterError("the dump %s has no default meteorology (zonemonthhour) for county %d, month %d"
                            % (db.name, county, month))
    zone = min(r["zoneID"] for r in rows)   # the lowest zoneID when a county has several zones
    where = "zonemonthhour of zone %d (county %d, month %d)" % (zone, county, month)
    by_hour = {}
    for r in rows:
        if r["zoneID"] != zone:
            continue
        hour = r["hourID"] - 1
        if not 0 <= hour <= 23 or hour in by_hour or r["temperature"] is None or r["relHumidity"] is None:
            raise ImporterError("%s: hourID %s is out of range 1-24, repeated or without values" % (where, r["hourID"]))
        check_weather(where, hour, r["temperature"], r["relHumidity"], None)
        by_hour[hour] = (float(r["temperature"]), float(r["relHumidity"]), None)
    if len(by_hour) != 24:
        raise ImporterError("%s: need all 24 hours, found %d" % (where, len(by_hour)))
    return conditions_of(where, by_hour)


def check_merged_ac(db, sc):
    """Refuse a weather file whose merged hours differ in the A/C activity terms of the month group.

    Hours with equal weather share one condition, and the condition's rates use the terms of its first hour
    (datadir.py), which is only right when every merged hour has the same terms."""
    month_group = next((r["monthGroupID"] for r in db.rows("monthofanyyear") if r["monthID"] == sc.month), None)
    terms = {r["hourID"] - 1: tuple(r[k] for k in ("ACActivityTermA", "ACActivityTermB", "ACActivityTermC"))
             for r in db.rows("monthgrouphour") if r["monthGroupID"] == month_group}
    first = {}
    for hour, cid in enumerate(sc.hourToCondition):
        first.setdefault(cid, hour)
        if terms.get(hour) != terms.get(first[cid]):
            raise ImporterError("hours %d and %d have the same weather but different A/C activity terms in the "
                                "database (month group %s), so one condition cannot serve both: give them "
                                "different weather" % (first[cid], hour, month_group))


def check_scenario(db, sc):
    """Refuse a county, year or month the dump does not hold, before any class is worked on."""
    for table, column, value, what in (("county", "countyID", sc.county, "county"), ("year", "yearID", sc.year, "year"),
                                       ("monthofanyyear", "monthID", sc.month, "month")):
        known = sorted({r[column] for r in db.rows(table)})
        if value not in known:
            shown = ", ".join(str(k) for k in known[:12]) + (" ..." if len(known) > 12 else "")
            raise ImporterError("%s %d is not in the dump %s (it has: %s)" % (what, value, db.name, shown))


def read_classes(path, fleet):
    """Class keys from a class list, or from the first column of a 'class,weight' fleet file."""
    out, seen = [], set()
    with open(path) as f:
        for n, line in enumerate(f, 1):
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            name = line.split(",")[0].strip() if fleet else line
            try:
                key = ClassKey.parse(name)
            except ValueError as e:
                raise ImporterError("%s line %d: %s" % (path, n, e)) from None
            if key not in seen:
                seen.add(key)
                out.append(key)
    if not out:
        raise ImporterError("%s: no classes listed" % path)
    return out


def parse_args(argv):
    p = argparse.ArgumentParser(description="Write a SUMO MOVES data directory from an EPA MOVES default database.")
    p.add_argument("--dump", help="MOVES default database dump (.sql or .zip)")
    p.add_argument("--download-tag", choices=sorted(TAGS), help="download EPA's dump for this release tag instead")
    p.add_argument("--download-dir", help="where --download-tag writes the zip")
    p.add_argument("--accept-epa-license", action="store_true",
                   help="confirm that you have read the EPA's terms for the download (the repository's License.txt)")
    p.add_argument("--county", type=int)
    p.add_argument("--year", type=int)
    p.add_argument("--month", type=int, choices=range(1, 13), metavar="1-12")
    p.add_argument("--day-type", choices=sorted(DAY_TYPES))
    p.add_argument("--conditions", help="CSV hour,tempF,rh[,pressure_inhg], hours 0-23")
    p.add_argument("--default-weather", action="store_true",
                   help="instead of --conditions: the hourly weather of the county's zone and the month from the "
                        "database (MOVES default meteorology)")
    p.add_argument("--classes", help="file with one class name per line")
    p.add_argument("--fleet", help="file with 'class,weight' lines (only the class names are used)")
    p.add_argument("--out", help="data directory to write")
    return p, p.parse_args(argv)


def main(argv=None):
    p, a = parse_args(sys.argv[1:] if argv is None else argv)
    if bool(a.dump) == bool(a.download_tag):
        p.error("give exactly one of --dump and --download-tag")
    if a.download_tag:
        if not a.download_dir:
            p.error("--download-tag needs --download-dir")
        if not a.accept_epa_license:
            print("The MOVES default database is downloaded from the EPA MOVES repository.\nRead the EPA's terms "
                  "(%s/blob/%s/License.txt, https://www.epa.gov/moves) and pass --accept-epa-license to download it."
                  % (REPO, a.download_tag), file=sys.stderr)
            return 2
    if bool(a.conditions) == a.default_weather:
        p.error("give exactly one of --conditions and --default-weather")
    for name in ("county", "year", "month", "day_type", "out"):
        if getattr(a, name) is None:
            p.error("--%s is required" % name.replace("_", "-"))
    if bool(a.classes) == bool(a.fleet):
        p.error("give exactly one of --classes and --fleet")
    try:
        dump_path = a.dump or download(a.download_tag, a.download_dir)
        csv_weather = None if a.default_weather else read_conditions(a.conditions)
        classes = read_classes(a.classes or a.fleet, bool(a.fleet))
        with movesdb.open_dump(dump_path) as db:
            check_scenario(db, Scenario(a.county, a.year, a.month, DAY_TYPES[a.day_type], [Condition(0, 0.0, 0.0)]))
            conditions, hour_map = csv_weather or default_conditions(db, a.county, a.month)
            sc = Scenario(a.county, a.year, a.month, DAY_TYPES[a.day_type], conditions, hour_map)
            check_merged_ac(db, sc)
            version = a.download_tag or datadir.MOVES_VERSIONS.get(db.name, "unknown")
            datadir.write(a.out, db, sc, classes, dump_path, version,
                          weather="MOVES default meteorology (zonemonthhour)" if a.default_weather else None)
    except (ImporterError, ValueError, OSError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1
    except zipfile.BadZipFile as e:
        print("error: %s is not a usable zip file (%s)" % (dump_path, e), file=sys.stderr)
        return 1
    except KeyError as e:
        print("error: the dump has no table %s that the import needs (an incomplete or unrelated dump?)"
              % (e.args[0] if e.args else "?"), file=sys.stderr)
        return 1
    except RuntimeError as e:
        print("error: cannot read %s: %s" % (dump_path, e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
