#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2010-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    railml_importTimetable.py
# @author  Jakob Erdmann
# @author  Michael Behrisch
# @date    2022-01-25


from __future__ import print_function
from __future__ import absolute_import
import os
import sys
import subprocess
from collections import defaultdict
import glob
from datetime import datetime, timedelta
import re

if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa
import railml_common
from sumolib.xml import parse, quoteattr


DATE_FORMAT = "%Y-%m-%d"
KMDIR_PENALTY = 600  # cost for stopping against the direction derived from kilometrage
NO_ROUTE_COST = 1e6  # cost for unconnected stops (requires a jump)
ROUTE_COSTS = dict()  # (stopID, stopID) -> cost
DUAROUTER = sumolib.checkBinary("duarouter")


def get_parser(output_required=True, date_default=None, **kwargs):
    """returns the parser for all timetable options (without the options from railml_common.addCommonOptions)"""
    kwargs.setdefault("description", "Import raiml timetable as SUMO route file")
    kwargs.setdefault("allowed_programs", ['duarouter'])
    op = sumolib.options.ArgumentParser(**kwargs)
    op.add_argument("-n", "--net-file", category="input", dest="netFile", type=op.net_file,
                    help="load net for validating routes")
    op.add_argument("-a", "--stop-files", category="input", dest="stopFiles", type=op.additional_file_list,
                    help="load known stops for filtering the written output")
    op.add_argument("--date", category="input", default=date_default,
                    help="define the day(s) to import: 'YYYYMMDD', a range 'YYYYMMDD-YYYYMMDD', "
                    "'first' (first day), 'firstWeek' (up to seven days from the first day) or 'all' (mandatory)")
    op.add_argument("--vtype", category="output", default="DEFAULT_RAILTYPE",
                    help="define the vehicle type name")
    op.add_argument("-o", "--output-file", category="output", dest="output", required=output_required,
                    help="define the output route file name")
    op.add_argument("--write-routes", action="store_true", dest="writeRoutes",
                    default=False, help="write complete routes instead of trips")
    op.add_argument("--ignore-trackinfo", action="store_true", dest="ignoreTrackInfo",
                    default=False, help="Guess all stop tracks based on routing")
    op.add_argument("--enforce-waypoint-time", action="store_true", dest="enforceWaypointTime",
                    default=False, help="Ensure that trains do not pass a waypoint before the scheduled time")
    op.add_argument("--priority-factor", type=float, dest="rpFactor",
                    help="Take into account edge routingType values scaled by FLOAT (routingTypes must correspond to integers in [0,4])")  # noqa
    op.add_argument("--min-stop-duration", dest="minStopTime", default=30, type=op.time,
                    help="Define minimim stop duration if not set in the input")
    op.add_argument("--debug-train", dest="debugTrainID",
                    help="Write debugging information for the given train ID")  # noqa
    op.add_argument("--add-jumps", action="store_true", dest="addJumps", default=False,
                    help="define stops with jumps to bridge gaps between unconnected stops (otherwise a warning is issued)")  # noqa
    op.add_argument("--fix-all", action="store_true", dest="fixAll", default=False,
                    help="apply all available automatic fixes (currently: --add-jumps, --ignore-trackinfo)")
    op.add_argument("--include-on-request", action="store_true", dest="includeOnRequest",
                    default=False, help="also import trains that only run on request")
    op.add_argument("--include-canceled", action="store_true", dest="includeCanceled",
                    default=False, help="also import canceled trains and train parts")
    return op


def get_options(args=None):
    op = get_parser()
    railml_common.addCommonOptions(op)
    try:
        options = op.parse_args(args=args)
    except (NotImplementedError, ValueError) as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    return process_options(options)


def process_options(options):

    if os.name == "nt":
        # selfmade wildcard expansion which is not done by Windows cmd
        options.infile = sum([glob.glob(f) for f in options.infile], [])

    error = railml_common.checkInput(options.infile, set(["timetable", "trainParts", "operatingPeriods"]))
    if error:
        print("Error: " + error, file=sys.stderr)
        sys.exit(1)
    railml_common.validateInput(options)

    if options.stopFiles:
        options.stopFiles = options.stopFiles.split(',')

    if options.fixAll:
        options.addJumps = True
        options.ignoreTrackInfo = True

    options.net = None
    if options.netFile:
        options.net = sumolib.net.readNet(options.netFile)
        if not options.stopFiles:
            print("Error: option --net-file requires option --stop-files", file=sys.stderr)
            sys.exit(1)

    if options.writeRoutes and not options.netFile:
        print("Error: option --write-routes requires option --net-file", file=sys.stderr)
        sys.exit(1)

    options.dateSpec = options.date
    options.trips = sumolib.miscutils.getBaseName(options.output) + ".trips.xml"
    return options


def readStops(options):
    if not options.stopFiles:
        return None
    stops = dict()
    for stopFile in options.stopFiles:
        for stop in parse(stopFile, ['busStop', 'trainStop']):
            stops[stop.id] = stop
    return stops


def readPeriods(options):
    timeTable = dict()  # id -> (start, end)
    for infile in options.infile:
        for ttp in parse(infile, 'timetablePeriod', ignoreXmlns=True):
            timeTable[ttp.id] = (
                datetime.strptime(ttp.startDate, DATE_FORMAT),
                datetime.strptime(ttp.endDate, DATE_FORMAT))

    periods = dict()  # id -> period
    minDate = None
    maxDate = None
    for infile in options.infile:
        for op in parse(infile, 'operatingPeriod', ignoreXmlns=True):
            if op.startDate is None:
                op.startDate = timeTable[op.timetablePeriodRef][0]
            else:
                op.startDate = datetime.strptime(op.startDate, DATE_FORMAT)
            if op.endDate is None:
                if op.timetablePeriodRef is None:
                    op.endDate = op.startDate
                else:
                    op.endDate = timeTable[op.timetablePeriodRef][1]
            else:
                op.endDate = datetime.strptime(op.endDate, DATE_FORMAT)
            periods[op.id] = op

            if minDate is None or minDate > op.startDate:
                minDate = op.startDate
            if maxDate is None or maxDate < op.endDate:
                maxDate = op.endDate

    if options.verbose:
        print("Read operating %s periods between %s and %s" % (len(periods), minDate, maxDate))

    options.dates = resolveDates(options.dateSpec, minDate, maxDate)
    return periods


def resolveDates(spec, minDate, maxDate):
    """convert the --date option into a list of dates, exits with an error message if it is not usable"""
    if minDate is None:
        print("Error: The input does not define any operating periods.", file=sys.stderr)
        sys.exit(1)
    rangeStr = "%s to %s" % (minDate.strftime("%Y%m%d"), maxDate.strftime("%Y%m%d"))
    if spec is None:
        print("Error: Option --date is mandatory. The timetable is valid from %s. Use 'first', 'firstWeek', 'all', "
              "YYYYMMDD or YYYYMMDD-YYYYMMDD." % rangeStr, file=sys.stderr)
        sys.exit(1)
    try:
        if spec == "first":
            start = end = minDate
        elif spec == "firstWeek":
            start, end = minDate, min(minDate + timedelta(days=6), maxDate)
        elif spec == "all":
            start, end = minDate, maxDate
        else:
            parts = spec.split('-')
            if len(parts) > 2:
                raise ValueError
            start = datetime.strptime(parts[0], "%Y%m%d")
            end = datetime.strptime(parts[-1], "%Y%m%d")
    except ValueError:
        print("Error: Invalid value '%s' for option --date. Use 'first', 'firstWeek', 'all', YYYYMMDD or YYYYMMDD-YYYYMMDD." %
              spec, file=sys.stderr)
        sys.exit(1)
    if end < start:
        print("Error: Invalid date range '%s' (end is before start)." % spec, file=sys.stderr)
        sys.exit(1)
    if start < minDate or end > maxDate:
        print("Warning: Option --date '%s' exceeds the timetable validity (%s)." % (spec, rangeStr), file=sys.stderr)
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


TIME_PATTERN = re.compile(r"^(\d+):(\d+):(\d+)(?:\.\d*)?(?:Z|[+-]\d\d:\d\d)?$")


def ttTime(times, kind):
    """returns the arrival or departure time of a times element as h:m:s, a midnight overrun
       (arrivalDay / departureDay) is returned as d:h:m:s. Fractions and time zones are dropped."""
    value = getattr(times, kind)
    if not value:
        return value
    m = TIME_PATTERN.match(value)
    if m is None:
        return value
    day = int(getattr(times, kind + "Day") or 0)
    hms = "%02d:%02d:%02d" % tuple(int(g) for g in m.groups())
    return "%s:%s" % (day, hms) if day else hms


def dayTime(time, day):
    """prefix a time with the day number (SUMO time format d:h:m:s) when it is not on the first day"""
    if day == 0 or not time:
        return time
    parts = time.split(":")
    if len(parts) == 4:
        return "%s:%s" % (int(parts[0]) + day, ":".join(parts[1:]))
    return "%s:%s" % (day, time)


def dateMatch(op, date):
    if date >= op.startDate and date <= op.endDate:
        days = (date - op.startDate).days
        return op.bitMask[days] == '1'
    else:
        return False


def readTrainParts(options, periods):
    trainParts = dict()  # id -> part
    nDateOK = 0
    for infile in options.infile:
        for tp in parse(infile, 'trainPart', ignoreXmlns=True):
            period = periods[tp.operatingPeriodRef[0].ref]
            tp.skip = True
            tp.dateOK = dateMatch(period, options.date)
            tp.runsToday = tp.dateOK
            tp.canceled = tp.dateOK and tp.cancellation in ("true", "1")
            if tp.canceled and not options.includeCanceled:
                # only this part is dropped, the other parts of the train are still imported
                tp.dateOK = False
            if tp.dateOK:
                nDateOK += 1
            trainParts[tp.id] = tp

    if options.verbose:
        print("Read %s trainParts and found %s that run on %s" % (len(trainParts), nDateOK, options.date))
    return trainParts


def isOnRequest(train, trainParts):
    return any(trainParts[tpRef.ref].onRequest in ("true", "1") and trainParts[tpRef.ref].dateOK
               for tps in train.trainPartSequence for tpRef in tps.trainPartRef)


def readTrains(options, trainParts):
    trains = dict()  # id -> train
    nTrains = 0
    nOnRequest = 0
    canceledTrains = []
    nPartlyCanceled = 0
    trainTypes = defaultdict(lambda: 0)
    for infile in options.infile:
        for train in parse(infile, 'train', ignoreXmlns=True):
            trainTypes[train.type] += 1
            train.params = dict()
            nTrains += 1
            foundParts = False
            if any(trainParts[tpRef.ref].canceled for tps in train.trainPartSequence for tpRef in tps.trainPartRef):
                nPartlyCanceled += 1
            for tps in train.trainPartSequence:
                for tpRef in tps.trainPartRef:
                    if trainParts[tpRef.ref].runsToday:
                        # keep train if at least one part is operational
                        foundParts = True
                        # train.params['activePart'] = tpRef.ref
                        break
            if foundParts:
                if not options.includeCanceled and (train.cancellation in ("true", "1") or
                                                    not any(trainParts[tpRef.ref].dateOK
                                                            for tps in train.trainPartSequence
                                                            for tpRef in tps.trainPartRef)):
                    canceledTrains.append(train.id)
                elif not options.includeOnRequest and isOnRequest(train, trainParts):
                    nOnRequest += 1
                else:
                    trains[train.id] = train

    if options.verbose:
        typesStr = ','.join(['%s:%s' % kv for kv in trainTypes.items()])
        nKeptOp = len([t for t in trains.values() if t.type == "operational"])
        print("Read %s trains (%s) and found %s operational trains that run on %s" %
              (nTrains, typesStr, nKeptOp, options.date))
        if nOnRequest:
            print("Excluded %s on-request trains (use --include-on-request to import them)" % nOnRequest)
        if canceledTrains or nPartlyCanceled:
            print("Excluded %s canceled trains and the canceled parts of %s trains (use --include-canceled to import them)" %
                  (len(canceledTrains), nPartlyCanceled))
    return trains, canceledTrains


def readCategories(options):
    """returns a dict of category id -> vType id"""
    categories = dict()
    for infile in options.infile:
        for cat in parse(infile, 'category', ignoreXmlns=True):
            categories[cat.id] = (cat.attr_name or cat.id).replace(' ', '_')
    return categories


def getTrainType(options, train, trainParts, categories):
    for tps in sorted(train.trainPartSequence, key=lambda tps: int(tps.sequence)):
        for tpRef in tps.trainPartRef:
            ref = trainParts[tpRef.ref].categoryRef
            if ref in categories:
                return categories[ref]
    return options.vtype


def readOCPS(options):
    ocpInfos = dict()  # id -> ocp
    for infile in options.infile:
        for ocps in parse(infile, 'operationControlPoints', ignoreXmlns=True):
            for ocp in ocps.ocp:
                ocpInfos[ocp.id] = ocp
    return ocpInfos


def getOCPs(options, train, trainParts, stops):
    ocps = []
    depart = None
    for tps in sorted(train.trainPartSequence, key=lambda tps: int(tps.sequence)):
        tps = [trainParts[tpr.ref] for tpr in tps.trainPartRef]
        dateOK = any(tp.dateOK for tp in tps)
        lines = '|'.join(sorted(list(set([tp.line for tp in tps if tp.line]))))
        # all parts of this trainPartSquence serve the same OCPS so we only look at the first one
        tp = tps[0]
        ocpPrev = None
        for ocp in sorted(tp.ocpsTT[0].ocpTT, key=lambda o: int(o.sequence)):
            # enhance with custom attributes
            ocp.timesDict = dict()
            for times in ocp.times:
                ocp.timesDict[times.scope] = times
            ocp.isWaypoint = ocp.ocpType == 'pass'
            ocp.line = lines
            ocp.active = dateOK
            ocp.stopID = getOCPID(options, ocp, ocpPrev)
            ocp.rawStopID = ocp.stopID
            ocp.exists = not stops
            ocps.append(ocp)

            if depart is None and dateOK:
                if ttTime(ocp.timesDict['scheduled'], 'arrival'):
                    depart = ttTime(ocp.timesDict['scheduled'], 'arrival')
                else:
                    depart = ttTime(ocp.timesDict['scheduled'], 'departure')
            ocpPrev = ocp

    if stops:
        # resolve stops (track and direction) after all ocps of the train are known
        kms = [getOCPKm(stops, ocp.ocpRef) for ocp in ocps]
        for i, ocp in enumerate(ocps):
            ocp.kmDir = getKmDir(kms, i)
            ocp.candidates = findCandidates(options, ocp, stops, ocp.rawStopID, options.ignoreTrackInfo, train)
        chooseStops(options, train, stops, [o for o in ocps if o.candidates])
        for ocp in ocps:
            ocp.exists = ocp.stopID in stops
    return depart, ocps


def getOCPKm(stops, ocpRef):
    for s, stop in stops.items():
        if getParam(stop, 'ocp', s.split('@')[-1]) == ocpRef and getParam(stop, 'km') is not None:
            return float(getParam(stop, 'km'))
    return None


def getKmDir(kms, i):
    """direction of kilometrage when arriving at ocp i (departing for the first ocp),
       'up' for increasing, 'down' for decreasing and None if unknown"""
    if kms[i] is None:
        return None
    for j in list(range(i - 1, -1, -1)) + list(range(i + 1, len(kms))):
        if kms[j] is not None and kms[j] != kms[i]:
            increasing = kms[i] > kms[j] if j < i else kms[j] > kms[i]
            return 'up' if increasing else 'down'
    return None


def parseDuration(value):
    """convert an ISO 8601 duration (e.g. PT1M30S) to seconds"""
    if not value:
        return None
    m = re.match(r"^P(?:(\d+)Y)?(?:(\d+)M)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?$", value)
    if not m:
        print("Warning: Ignoring invalid duration '%s'." % value, file=sys.stderr)
        return 0.
    y, mo, d, h, mi, sec = [float(g) if g else 0. for g in m.groups()]
    return ((((y * 12 + mo) * 30 + d) * 24 + h) * 60 + mi) * 60 + sec


def getStopTimes(ocp):
    """returns (minimalTime, operationalReserve, additionalReserve) in seconds
       from ocpTT/stopDescription/stopTimes"""
    for sd in ocp.stopDescription or []:
        for st in sd.stopTimes or []:
            return (parseDuration(st.minimalTime), parseDuration(st.operationalReserve),
                    parseDuration(st.additionalReserve))
    return None, None, None


def getOCPSection(ocp):
    if ocp.sectionTT and ocp.sectionTT[0].trackRef:
        return ocp.sectionTT[0].trackRef[0].ref
    return None


def getOCPID(options, ocp, ocpPrev):
    if getOCPSection(ocp) is not None:
        return "%s@%s" % (getOCPSection(ocp), ocp.ocpRef)
    elif ocpPrev and getOCPSection(ocpPrev) is not None:
        return "%s@%s" % (getOCPSection(ocpPrev), ocp.ocpRef)
    elif ocp.trackInfo:
        return ocp.ocpRef + '_' + ocp.trackInfo
    else:
        # todo: load candidate trainStops and select based on trackRef, stopDescription and platformEdgeRef
        return ocp.ocpRef


def getParam(stop, key, default=None):
    if stop.param:
        for p in stop.param:
            if p.key == key:
                return p.value
    return default


def getStopEdge(options, stop):
    return options.net.getEdge(sumolib.net.lane2edge(stop.lane))


def sameTrack(trackInfo, trackID):
    # ignore leading zeros ('1' == '01')
    return trackID is not None and trackInfo.lstrip('0') == trackID.lstrip('0')


def findCandidates(options, ocp, stops, stopID, ignoreTrackInfo, train):
    """find the trainStops written by railml_importInfrastructure.py that match stopID or ocp
       (ids are 'track@ocp' and '-track@ocp' for the reverse direction)"""
    candidates = [s for s in (stopID, "-" + stopID) if s in stops]
    if not candidates:
        candidates = sorted([s for s, stop in stops.items()
                             if getParam(stop, 'ocp', s.split('@')[-1]) == ocp.ocpRef])
    if len(candidates) > 1 and ocp.trackInfo and not ignoreTrackInfo:
        # prefer stops on a track whose code or name matches trackInfo
        named = [s for s in candidates
                 if sameTrack(ocp.trackInfo, getParam(stops[s], 'trackCode'))
                 or sameTrack(ocp.trackInfo, getParam(stops[s], 'trackName'))]
        if train.id == options.debugTrainID:
            print(ocp.ocpRef, stopID, "candidates", candidates, "named", named)
        if named:
            candidates = named
    return candidates


def getStopCost(options, stops, ocp, stopID):
    """penalty for a stop whose edge runs against the driving direction derived from kilometrage"""
    kmDir = getParam(stops[stopID], 'kmDir')
    return KMDIR_PENALTY if ocp.kmDir and kmDir and kmDir != ocp.kmDir else 0


def getRouteCost(options, stops, stopID1, stopID2):
    """travel time between two stops (NO_ROUTE_COST if they are not connected)"""
    if not options.net:
        return 0
    if (stopID1, stopID2) not in ROUTE_COSTS:
        stop1 = stops[stopID1]
        stop2 = stops[stopID2]
        path, cost = options.net.getFastestPath(getStopEdge(options, stop1), getStopEdge(options, stop2),
                                                vClass="rail", reversalPenalty=300, fromPos=float(stop1.endPos),
                                                toPos=float(stop2.endPos),
                                                preferences=options.preferences)
        ROUTE_COSTS[(stopID1, stopID2)] = cost if path else NO_ROUTE_COST
    return ROUTE_COSTS[(stopID1, stopID2)]


def chooseStops(options, train, stops, ocps):
    """select one candidate per ocp so that the sum of route costs between consecutive stops
       and direction penalties is minimal"""
    best = dict([(s, (getStopCost(options, stops, ocps[0], s), [s])) for s in ocps[0].candidates]) if ocps else {}
    for ocp in ocps[1:]:
        best = dict([(s, min([(cost + getRouteCost(options, stops, path[-1], s) + getStopCost(options, stops, ocp, s),
                               path + [s]) for cost, path in best.values()]))
                     for s in ocp.candidates])
        if train.id == options.debugTrainID:
            print(ocp.ocpRef)
            for item in best.items():
                print("   ", item)
    if best:
        for ocp, stopID in zip(ocps, min(best.values())[1]):
            ocp.stopID = stopID


def getAvailableTime(ocp1, ocp2):
    """scheduled time between leaving the first and arriving at the second ocp (None if not defined)"""
    leave = ttTime(ocp1.timesDict['scheduled'], 'departure') or ttTime(ocp1.timesDict['scheduled'], 'arrival')
    arrive = ttTime(ocp2.timesDict['scheduled'], 'arrival') or ttTime(ocp2.timesDict['scheduled'], 'departure')
    if not leave or not arrive:
        return None
    available = sumolib.miscutils.parseTime(arrive) - sumolib.miscutils.parseTime(leave)
    return available + 86400 if available < 0 else available


def collectTrains(options, trains, trainParts, stops):
    """returns the sorted list of trains to write and the number of skipped trains"""
    nSkipped = 0
    trainList = []
    for trainID, t in trains.items():
        if t.type == "commercial":
            # we only write 'operational' trains
            continue
        depart, ocps = getOCPs(options, t, trainParts, stops)
        if not options.waypoints:
            ocps = [o for o in ocps if not o.isWaypoint]
        if not any([o for o in ocps if o.exists]):
            nSkipped += 1
        elif not ocps:
            nSkipped += 1
        else:
            trainList.append((depart, trainID, t, ocps))
    trainList.sort(key=lambda x: sumolib.miscutils.parseTime(x[0]) if x[0] else 0)
    return trainList, nSkipped


def writeTrains(options, periods, stops, ocpInfos, categories):
    nSkipped = 0
    nUnconnected = 0
    nTooSlow = 0
    outfileName = options.trips if options.writeRoutes else options.output
    with sumolib.openz(outfileName, 'w') as fout:
        sumolib.writeXMLHeader(fout, "$Id$", "routes", options=options)
        for vType in sorted(set(categories.values()) - set([options.vtype])):
            fout.write('    <vType id="%s" vClass="rail"/>\n' % vType)
        for day, date in enumerate(options.dates):
            # the ocp objects are modified in place so each day has to be written before reading the next
            options.date = date
            trainParts = readTrainParts(options, periods)
            trains, canceledTrains = readTrains(options, trainParts)
            trainList, skipped = collectTrains(options, trains, trainParts, stops)
            nSkipped += skipped
            unconnected, tooSlow = writeDay(options, fout, day, trainList, trainParts, stops, ocpInfos, categories)
            nUnconnected += unconnected
            nTooSlow += tooSlow
        for trainID in canceledTrains:
            fout.write('    <!-- canceled train %s -->\n' % railml_common.comment(trainID))
        fout.write('</routes>\n')

    if options.verbose and nSkipped > 0:
        print("Skipped %s trains without stops or waypoints" % nSkipped)
    if nUnconnected > 0:
        print("%s %s between unconnected stops" % ("Added jumps" if options.addJumps else "Found gaps", nUnconnected),
              file=sys.stderr)
    if nTooSlow > 0:
        print("Found %s connections where the scheduled time is shorter than the minimal travel time" % nTooSlow,
              file=sys.stderr)


def writeDay(options, fout, day, trainList, trainParts, stops, ocpInfos, categories):
    nUnconnected = 0
    nTooSlow = 0
    suffix = date2suffix(options, day)
    for depart, trainID, t, ocps in trainList:
        line = next((ocp.line for ocp in ocps if ocp.active and ocp.exists), None)
        lineAttr = ' line=%s' % quoteattr(line) if line else ''
        fout.write('    <trip id="%s%s" depart="%s" departPos="stop" type="%s"%s>\n' % (
            trainID, suffix, dayTime(depart, day), getTrainType(options, t, trainParts, categories), lineAttr))

        for i, ocp in enumerate(ocps):
            actual = ''
            if 'actual' in ocp.timesDict:
                started = dayTime(ttTime(ocp.timesDict['actual'], 'arrival'), day)
                if started:
                    actual += ' started="%s"' % started
                ended = dayTime(ttTime(ocp.timesDict['actual'], 'departure'), day)
                if ended:
                    actual += ' ended="%s"' % ended
            arrival = dayTime(ttTime(ocp.timesDict['scheduled'], 'arrival'), day)
            if arrival:
                arrival = ' arrival="%s"' % arrival
            else:
                arrival = ''
            stopParams = []
            until = dayTime(ttTime(ocp.timesDict['scheduled'], 'departure'), day)
            if until:
                if ocp.isWaypoint and not options.enforceWaypointTime:
                    # do not enforce passing time
                    stopParams.append(("scheduled", "%s" % until))
                    until = ''
                else:
                    until = ' until="%s"' % until
            else:
                until = ''

            minimalTime, operationalReserve, additionalReserve = getStopTimes(ocp)
            duration = options.minStopTime if minimalTime is None else minimalTime
            if additionalReserve is not None:
                duration += additionalReserve
            if operationalReserve is not None:
                stopParams.append(("operationalReserve", "%s" % operationalReserve))
            if additionalReserve is not None:
                stopParams.append(("additionalReserve", "%s" % additionalReserve))
            if duration > 0 and not ocp.isWaypoint:
                until += ' duration="%s"' % duration

            speed = ''
            if ocp.isWaypoint:
                speed = ' speed="999"'
            lineAttr = ''
            if ocp.active and ocp.exists and ocp.line != line:
                line = ocp.line
                if line:
                    lineAttr = ' line=%s' % quoteattr(line)

            commentStart = ''
            commentEnd = ''
            if not ocp.active:
                commentStart = '!--'
                commentEnd = '--'
            elif not ocp.exists:
                commentStart = '!--'
                commentEnd = ' MISSING_STOP --'

            jumpAttr = ''
            if options.net and ocp.exists and ocp.active:
                # find next valid stop (that is not commented out) and check connectivity
                ocpID2 = None
                for ocp2 in ocps[i + 1:]:
                    if ocp2.exists and ocp2.active:
                        ocpID2 = ocp2.stopID
                        break
                if ocpID2:
                    stop1 = stops[ocp.stopID]
                    stop2 = stops[ocpID2]
                    fromEdge = options.net.getEdge(sumolib.net.lane2edge(stop1.lane))
                    toEdge = options.net.getEdge(sumolib.net.lane2edge(stop2.lane))
                    path, cost = options.net.getFastestPath(fromEdge, toEdge, vClass="rail", reversalPenalty=300,
                                                            fromPos=float(stop1.endPos), toPos=float(stop2.endPos))
                    if not path:
                        nUnconnected += 1
                        if options.addJumps:
                            jumpAttr = ' jump="0"'
                        print("Warning: No connection for train '%s' between stops '%s' and '%s'%s." % (
                            trainID, ocp.stopID, ocpID2, "" if options.addJumps else
                            " (use --add-jumps to bridge the gap)"), file=sys.stderr)
                    else:
                        available = getAvailableTime(ocp, ocp2)
                        if available is not None:
                            # the reversal penalty only serves route choice and is not part of the travel time
                            cost = options.net.getFastestPath(fromEdge, toEdge, vClass="rail", reversalPenalty=0,
                                                              fromPos=float(stop1.endPos),
                                                              toPos=float(stop2.endPos))[1]
                        if available is not None and available < cost:
                            nTooSlow += 1
                            print("Warning: Train '%s' needs at least %ss between stops '%s' and '%s' "
                                  "but only %ss are scheduled." % (
                                      trainID, int(cost), ocp.stopID, ocpID2, int(available)), file=sys.stderr)
            stopDescription = ocp.stopDescription[0] if ocp.stopDescription else None
            nonCommercial = stopDescription is not None and stopDescription.commercial in ("false", "0")
            onDemand = ''
            if stopDescription is not None and not nonCommercial and stopDescription.stopOnRequest == "true":
                onDemand = ' onDemand="true"'

            if 'published' in ocp.timesDict:
                published = ocp.timesDict['published']
                if ttTime(published, 'arrival'):
                    stopParams.append(("published.arrival", dayTime(ttTime(published, 'arrival'), day)))
                if ttTime(published, 'departure'):
                    stopParams.append(("published.departure", dayTime(ttTime(published, 'departure'), day)))

            passengerAccess = ''
            if nonCommercial:
                passengerAccess = ' boardingClasses="" unboardingClasses=""'
                stopParams.append(("commercial", "false"))
                if stopDescription.operationalStopOrdered in ("true", "1"):
                    stopParams.append(("operationalStopOrdered", "true"))

            extra = '  <!-- %s -->' % railml_common.comment(ocpInfos[ocp.ocpRef].attr_name)
            stopAttrs = arrival + until + actual + speed + lineAttr + jumpAttr + onDemand + passengerAccess

            if stopParams and not commentStart:
                fout.write(' ' * 8 + '<stop trainStop="%s" %s>%s\n' % (ocp.stopID, stopAttrs, extra))
                for kv in stopParams:
                    fout.write(' ' * 12 + '<param key="%s" value="%s"/>\n' % kv)
                fout.write(' ' * 8 + '</stop>\n')
            else:
                fout.write(' ' * 8 + '<%sstop trainStop="%s" %s/%s>%s\n' % (
                    commentStart, ocp.stopID, stopAttrs, commentEnd, extra))

        for kv in t.params.items():
            fout.write(' ' * 8 + '<param key="%s" value="%s"/>\n' % kv)

        fout.write('    </trip>\n')
    return nUnconnected, nTooSlow


def date2suffix(options, day):
    return "_" + options.dates[day].strftime("%Y%m%d") if len(options.dates) > 1 else ""


def main(options):
    options.preferences = {}
    if options.rpFactor is not None:
        for i in range(5):
            alpha = (4 - i) / 4
            options.preferences[str(i)] = alpha * 1 / (1 + options.rpFactor) + (1 - alpha)

    periods = readPeriods(options)
    stops = readStops(options)
    ocpInfos = readOCPS(options)
    categories = readCategories(options)
    writeTrains(options, periods, stops, ocpInfos, categories)
    if options.writeRoutes:
        duaArgs = [DUAROUTER, "-n", options.netFile,
                   "-a", ','.join(options.stopFiles),
                   "-r", options.trips,
                   "-o", options.output,
                   "-H", "--no-step-log", "--ptline-routing"]
        if options.rpFactor:
            duaArgs += ["--weights.priority-factor", str(options.rpFactor)]
        subprocess.call(duaArgs)
    return True


if __name__ == "__main__":
    if not main(get_options()):
        print("Error: Timetable data couldn't be imported as requested. "
              "Try the --verbose option to output more details on the failure.")
        sys.exit(1)
