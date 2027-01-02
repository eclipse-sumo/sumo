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
from collections import defaultdict, namedtuple
import glob
from datetime import datetime, timedelta
import re

if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa
import railml_common
import railml_rostering
from railml_rollingstock import RollingStock
from sumolib.xml import parse, quoteattr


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
    op.add_argument("--use-rostering", action="store_true", dest="useRostering",
                    help="link operational trains that use the same rolling stock in the railML rostering")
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
    periods = dict()  # id -> period
    minDate = None
    maxDate = None
    for op in railml_common.parseOperatingPeriods(options.infile, includeUndated=True):
        periods[op.id] = op
        if op.startDate is None:
            print("Warning: operatingPeriod '%s' has neither startDate nor a valid timetablePeriodRef." %
                  op.id, file=sys.stderr)
            continue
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
        print("Error: Invalid value '%s' for option --date. "
              "Use 'first', 'firstWeek', 'all', YYYYMMDD or YYYYMMDD-YYYYMMDD." %
              spec, file=sys.stderr)
        sys.exit(1)
    if end < start:
        print("Error: Invalid date range '%s' (end is before start)." % spec, file=sys.stderr)
        sys.exit(1)
    if start < minDate or end > maxDate:
        print("Warning: Option --date '%s' exceeds the timetable validity (%s)." % (spec, rangeStr), file=sys.stderr)
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def dayTime(time, day):
    """prefix a time with the day number (SUMO time format d:h:m:s) when it is not on the first day"""
    return time if day == 0 or not time else "%s:%s" % (day, time)


def dateMatch(op, date):
    if op.startDate is None:
        return True
    if date >= op.startDate and date <= op.endDate:
        if op.bitMask is None:
            return True
        days = (date - op.origin).days
        return 0 <= days < len(op.bitMask) and op.bitMask[days] == '1'
    else:
        return False


def readTrainParts(options, periods):
    trainParts = dict()  # id -> part
    nDateOK = 0
    for infile in options.infile:
        for tp in parse(infile, 'trainPart', ignoreXmlns=True):
            period = periods.get(tp.operatingPeriodRef[0].ref) if tp.operatingPeriodRef else None
            tp.skip = True
            tp.dateOK = period is None or dateMatch(period, options.date)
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
            print("Excluded %s canceled trains and the canceled parts of %s trains "
                  "(use --include-canceled to import them)" %
                  (len(canceledTrains), nPartlyCanceled))
    return trains, canceledTrains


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
                if ocp.timesDict['scheduled'].arrival:
                    depart = ocp.timesDict['scheduled'].arrival
                else:
                    depart = ocp.timesDict['scheduled'].departure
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
    leave = ocp1.timesDict['scheduled'].departure or ocp1.timesDict['scheduled'].arrival
    arrive = ocp2.timesDict['scheduled'].arrival or ocp2.timesDict['scheduled'].departure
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
    trainList.sort(key=lambda x: x[0])
    return trainList, nSkipped


RosterStop = namedtuple('RosterStop', 'ocp day departure duration trip line',
                        defaults=(None, 0, None, None))


def scheduledTime(ocp, names, day):
    for name in names:
        times = ocp.timesDict['scheduled']
        value = getattr(times, name)
        if value:
            return railml_rostering.seconds(value, day + int(getattr(times, name + 'Day') or 0))
    return None


def routeTime(ocp, name, day, roster):
    if not roster:
        return dayTime(getattr(ocp.timesDict['scheduled'], name), day)
    value = scheduledTime(ocp, (name,), day)
    return '' if value is None else ('%.12g' % value)


def trainDeparture(day, trainEntry, chained):
    depart, _, _, ocps = trainEntry
    if not chained:
        return dayTime(depart, day)
    start = next(ocp for ocp in ocps if ocp.active)
    return routeTime(start, 'arrival', day, True) or routeTime(start, 'departure', day, True)


def stopDuration(options, ocp):
    minimalTime, operationalReserve, additionalReserve = getStopTimes(ocp)
    duration = options.minStopTime if minimalTime is None else minimalTime
    return duration + (additionalReserve or 0), operationalReserve, additionalReserve


def applyRostering(options, periods, stops, rosterTrains, partRuns):
    endpoints = {}
    runTimes = {}
    hasLine = set()
    for key, (_, _, _, ocps) in rosterTrains.items():
        active = [ocp for ocp in ocps if ocp.active]
        if len(active) < 2 or not active[0].exists or not active[-1].exists:
            continue
        first, last = active[0], active[-1]
        if any(ocp.line for ocp in active if ocp.exists):
            hasLine.add(key)
        depart = scheduledTime(first, ('departure', 'arrival'), key[0])
        arrival = scheduledTime(last, ('arrival', 'departure'), key[0])
        if depart is not None and arrival is not None and arrival >= depart:
            endpoints[key] = first, last
            runTimes[key] = depart, arrival

    outgoing = defaultdict(dict)
    incoming = defaultdict(set)
    for handoff, stations in railml_rostering.read_handoffs(
            options, periods, partRuns, runTimes, dateMatch, parseDuration):
        source, target = handoff.source, handoff.target
        depart_from, arrive_from = runTimes[source]
        depart_to, _ = runTimes[target]
        first = endpoints[target][0]
        last = endpoints[source][1]
        if (depart_to <= depart_from or depart_to < arrive_from or last.ocpRef != first.ocpRef
                or stations - {last.ocpRef} or last.isWaypoint or first.isWaypoint
                or (not first.line and source in hasLine)):
            continue
        if last.stopID != first.stopID:
            if options.net is None:
                continue
            from_stop, to_stop = stops[last.stopID], stops[first.stopID]
            path, _ = options.net.getFastestPath(getStopEdge(options, from_stop), getStopEdge(options, to_stop),
                                                 vClass="rail", fromPos=float(from_stop.endPos),
                                                 toPos=float(to_stop.endPos))
            if not path:
                continue
        if target not in outgoing[source] or (handoff.begin, handoff.duration) > (
                outgoing[source][target].begin, outgoing[source][target].duration):
            outgoing[source][target] = handoff
        incoming[target].add(source)

    links = {}
    linked = set()
    for source, targets in outgoing.items():
        for target, handoff in targets.items():
            if len(targets) == 1 and len(incoming[target]) == 1:
                links[source] = handoff
                linked.add(target)
            else:
                print("Warning: Ambiguous railML rostering between '%s' and '%s'."
                      % (source[1], target[1]), file=sys.stderr)
    return links, linked


def rosterStops(options, day, trainID, ocps, rosterTrains, links):
    result = [RosterStop(ocp, day) for ocp in ocps]
    key = (day, trainID)
    while key in links:
        handoff = links[key]
        otherDay, otherID = handoff.target
        _, _, _, otherOCPs = rosterTrains[handoff.target]
        stops = [RosterStop(ocp, otherDay) for ocp in otherOCPs]
        end = max(i for i, stop in enumerate(result) if stop.ocp.active and stop.ocp.exists)
        start = next(i for i, stop in enumerate(stops) if stop.ocp.active and stop.ocp.exists)
        terminal, departure = result[end], stops[start]
        tripID = otherID + date2suffix(options, otherDay)
        until = '%.12g' % handoff.begin
        if terminal.ocp.stopID == departure.ocp.stopID:
            originDuration, _, _ = stopDuration(options, departure.ocp)
            result[end] = terminal._replace(departure=until, duration=max(originDuration, handoff.duration),
                                             trip=tripID, line=departure.ocp.line)
            del stops[start]
        else:
            result[end] = terminal._replace(duration=handoff.duration)
            stops[start] = departure._replace(departure=until, trip=tripID, line=departure.ocp.line)
        result.extend(stops)
        key = handoff.target
    return result


def writeTrains(options, periods, stops, ocpInfos, rollingStock):
    nSkipped = 0
    nUnconnected = 0
    nTooSlow = 0
    categories = rollingStock.categories
    rollingStock.used_ids.update(categories.values())
    rollingStock.used_ids.add(options.vtype)
    useRostering = getattr(options, 'useRostering', False)
    outfileName = options.trips if options.writeRoutes else options.output
    with sumolib.openz(outfileName, 'w') as fout:
        sumolib.writeXMLHeader(fout, "$Id$", "routes", options=options)
        for vType in sorted(set(categories.values()) - set([options.vtype])):
            fout.write('    <vType id="%s" vClass="rail"/>\n' % vType)
        rosterTrains = {}
        partRuns = {}
        for day, date in enumerate(options.dates):
            options.date = date
            trainParts = readTrainParts(options, periods)
            trains, canceledTrains = readTrains(options, trainParts)
            trainList, skipped = collectTrains(options, trains, trainParts, stops)
            nSkipped += skipped
            if useRostering:
                for entry in trainList:
                    _, trainID, train, _ = entry
                    run = (day, trainID)
                    rosterTrains[run] = entry
                    sequences = [[ref.ref for ref in seq.trainPartRef if trainParts[ref.ref].dateOK]
                                 for seq in sorted(train.trainPartSequence, key=lambda seq: int(seq.sequence))]
                    if all(len(refs) <= 1 for refs in sequences):
                        refs = [refs[0] for refs in sequences if refs]
                        for i, ref in enumerate(refs):
                            part = day, ref
                            partRuns[part] = (run, i == 0, i == len(refs) - 1) if part not in partRuns else None
            else:
                unconnected, tooSlow = writeDay(
                    options, fout, day, trainList, trainParts, stops, ocpInfos, categories, rollingStock)
                nUnconnected += unconnected
                nTooSlow += tooSlow
        if useRostering:
            links, linked = applyRostering(options, periods, stops, rosterTrains, partRuns)
            roster = rosterTrains, links
            toWrite = sorted((run for run in rosterTrains if run not in linked),
                             key=lambda run: sumolib.miscutils.parseTime(
                                 trainDeparture(run[0], rosterTrains[run], run in links)))
            for run in toWrite:
                unconnected, tooSlow = writeDay(
                    options, fout, run[0], [rosterTrains[run]], trainParts, stops, ocpInfos,
                    categories, rollingStock, roster)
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


def writeDay(options, fout, day, trainList, trainParts, stops, ocpInfos, categories, rollingStock=None, roster=None):
    nUnconnected = 0
    nTooSlow = 0
    suffix = date2suffix(options, day)
    for entry in trainList:
        _, trainID, t, ocps = entry
        line = next((ocp.line for ocp in ocps if ocp.active and ocp.exists), None)
        lineAttr = ' line=%s' % quoteattr(line) if line else ''
        chained = roster is not None and (day, trainID) in roster[1]
        departTime = trainDeparture(day, entry, chained)
        typeID = getTrainType(options, t, trainParts, categories)
        if rollingStock is not None:
            typeID = rollingStock.train_type(fout, typeID, t, trainParts)
        fout.write('    <trip id="%s%s" depart="%s" departPos="stop" type=%s%s>\n' % (
            trainID, suffix, departTime, quoteattr(typeID), lineAttr))

        plannedStops = ([RosterStop(ocp, day) for ocp in ocps] if not chained else
                        rosterStops(options, day, trainID, ocps, roster[0], roster[1]))
        for i, plan in enumerate(plannedStops):
            ocp, stopDay = plan.ocp, plan.day
            actual = ''
            if 'actual' in ocp.timesDict:
                started = dayTime(ocp.timesDict['actual'].arrival, stopDay)
                if started:
                    actual += ' started="%s"' % started
                ended = None if plan.departure else dayTime(ocp.timesDict['actual'].departure, stopDay)
                if ended:
                    actual += ' ended="%s"' % ended
            arrival = routeTime(ocp, 'arrival', stopDay, chained)
            if arrival:
                arrival = ' arrival="%s"' % arrival
            else:
                arrival = ''
            stopParams = []
            until = plan.departure or routeTime(ocp, 'departure', stopDay, chained)
            if until:
                if ocp.isWaypoint and not options.enforceWaypointTime:
                    # do not enforce passing time
                    stopParams.append(("scheduled", "%s" % until))
                    until = ''
                else:
                    until = ' until="%s"' % until
            else:
                until = ''

            duration, operationalReserve, additionalReserve = stopDuration(options, ocp)
            if operationalReserve is not None:
                stopParams.append(("operationalReserve", "%s" % operationalReserve))
            if additionalReserve is not None:
                stopParams.append(("additionalReserve", "%s" % additionalReserve))
            duration = max(duration, plan.duration)
            if duration > 0 and not ocp.isWaypoint:
                until += ' duration="%s"' % duration

            speed = ''
            if ocp.isWaypoint:
                speed = ' speed="999"'
            lineAttr = ''
            stopLine = ocp.line if plan.line is None else plan.line
            if ocp.active and ocp.exists and stopLine != line:
                line = stopLine
                if line:
                    lineAttr = ' line=%s' % quoteattr(line)
            if plan.trip:
                lineAttr += ' tripId=%s' % quoteattr(plan.trip)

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
                for plan2 in plannedStops[i + 1:]:
                    ocp2 = plan2.ocp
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
                        if not chained:
                            available = getAvailableTime(ocp, ocp2)
                        else:
                            leave = (float(plan.departure) if plan.departure else
                                     scheduledTime(ocp, ('departure', 'arrival'), stopDay))
                            arrive = scheduledTime(ocp2, ('arrival', 'departure'), plan2.day)
                            available = arrive - leave if arrive is not None and leave is not None else None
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
            if (not plan.trip and not plan.duration and stopDescription is not None
                    and not nonCommercial and stopDescription.stopOnRequest == "true"):
                onDemand = ' onDemand="true"'

            if 'published' in ocp.timesDict:
                published = ocp.timesDict['published']
                if published.arrival:
                    stopParams.append(("published.arrival", dayTime(published.arrival, stopDay)))
                if published.departure:
                    stopParams.append(("published.departure", dayTime(published.departure, stopDay)))

            passengerAccess = ''
            if nonCommercial:
                passengerAccess = ' boardingClasses="" unboardingClasses=""'
                stopParams.append(("commercial", "false"))
                if stopDescription.operationalStopOrdered in ("true", "1"):
                    stopParams.append(("operationalStopOrdered", "true"))
            elif stopDescription is not None:
                if stopDescription.onOff == "on":
                    passengerAccess = ' unboardingClasses=""'
                elif stopDescription.onOff == "off":
                    passengerAccess = ' boardingClasses=""'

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
    rollingStock = RollingStock(options.infile)
    writeTrains(options, periods, stops, ocpInfos, rollingStock)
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
