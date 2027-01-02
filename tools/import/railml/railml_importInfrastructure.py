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

# @file    railml_importInfrastructure.py
# @author  Jakob Erdmann
# @author  Michael Behrisch
# @date    2022-01-25


from __future__ import print_function
from __future__ import absolute_import
import itertools
import colorsys
import os
import sys
import subprocess
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import datetime, timedelta
from functools import lru_cache
from io import StringIO
from tempfile import TemporaryDirectory
import pyproj
import math
import re
import glob
if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa
import railml_common
from sumolib.miscutils import euclidean
from sumolib.geomhelper import move2side
from sumolib.xml import parse, parse_fast, quoteattr
from sumolib.xml.parsing import compound_object
import randomTrips

NETCONVERT = sumolib.checkBinary('netconvert')
SUMO = sumolib.checkBinary('sumo')
IMPORTED_SIGNALS = ["main", "combined"]
STOP_OCPS = ['station', 'stoppingPoint', 'depot', 'siding']
TrackEdge = compound_object("edge", ("id", "from", "to", "shape", "type", "routingType", "name",
                                     "distance", "length", "speed"))
JumpEdge = compound_object("edge", ("id", "from", "to", "type", "length", "width", "speed"))
MacroEdge = compound_object("edge", ("id", "from", "to", "type", "speed", "length"))
CrossingEdge = compound_object("edge", ("id", "from", "to", "allow", "spreadType", "width"))
PlatformEdge = compound_object("edge", ("id", "from", "to", "allow", "shape", "name", "length"))
TrackSplit = compound_object("split", ("id", "pos", "idAfter", "type", "speed", "distance", "name"))
MARKER_STYLES = {
    "switch":             ("128,128,128", 1,   11.4),
    "crossing":           ("160,128,128", 1,   10.4),
    "levelCrossing":      ("80,120,160",  1,   10.4),
    "signal:main":        ("255,128,128", 1,   10.4),
    "signal:combined":    ("255,255,128", 1,   10.4),
    "signal":             ("255,255,128", 1,   10.4),
    "trackCircuitBorder": ("128,255,128", 1.5, 10.35),
    "trainDetector":      ("255,128,0",   2,   10.3),
    "stopPost":           ("120,25,255",  2.25, 10.2),
    "balise":             ("128,128,255", 2.5, 10.1),
    "derailer":           ("255,0,0",     3,   10.0),

    "crossed:river":      ("0,64,255",    3,   -2),
    "crossed:road":       ("180,180,180", 3,    0),
    "crossed":            ("128,128,128", 3,   -1),
    "bridge":             ("80,80,160",   3,   -1),
    "tunnel":             ("80,80,80",    3,   -1),
}


def markerStyle(kind, polygon=False):
    color, size, layer = MARKER_STYLES.get(kind, MARKER_STYLES.get(kind.split(":")[0], ("0,128,255", 3, 10)))
    if polygon:
        return 'color="%s" lineWidth="%s" layer="%s"' % (color, size, layer)
    return 'color="%s" width="%s" height="%s" layer="%s"' % (color, size, size, layer)


def get_parser(date_default=None, **kwargs):
    """returns the parser for all infrastructure options (without the options from railml_common.addCommonOptions)"""
    kwargs.setdefault("description", "Import railml infrastructure as SUMO .net.xml file")
    op = sumolib.options.ArgumentParser(**kwargs)
    op.add_argument("-o", "--output-basename", category="output", dest="basename",
                    default="net", help="define the base name of all output files")
    op.add_argument("--stop-length", type=float, dest="stopLength", metavar="FLOAT",
                    default=200.0, help="default length for trainStops")
    op.add_argument("--road-length", type=float, dest="roadLength", metavar="FLOAT",
                    default=100.0, help="length of each road arm at a level crossing in meters")
    op.add_argument("--no-geo", action="store_true", dest="noGeo",
                    default=False, help="ignore geo coordinates in input")
    op.add_argument("--major-offset", type=float, dest="majorOffset", metavar="FLOAT",
                    default=200.0, help="default offset between disconnected track groups")
    op.add_argument("--minor-offset", type=float, dest="minorOffset", metavar="FLOAT",
                    default=20.0, help="default offset between parallel tracks")
    op.add_argument("--scale", type=float, metavar="FLOAT", dest="scale",
                    default=1.0, help="scale trackVis and abstract coordinates with the given factor")
    op.add_argument("--visualization", category="input",
                    help="ID of the infrastructure visualization to use for the abstract layout (default: first)")
    op.add_argument("--states", default="operational", help="comma-separated list of states/state@status values "
                    "that are imported (elements with other states or with disabled=true are skipped)")
    op.add_argument("--date", category="input", default=date_default,
                    help="evaluate the temporal validity of states (startDateTime/endDateTime or operatingPeriodRef) "
                    "for the given 'YYYYMMDD' (the whole day) or 'YYYYMMDDTHH:MM[:SS]' (a moment); "
                    "without it (or with any other value, e.g. the timetable keywords) "
                    "the temporal restrictions are ignored")
    op.add_argument("--bidi", action="store_true",
                    default=False, help="make all tracks bidirectional")
    op.add_argument("--no-shunting", action="store_true", dest="noShunting",
                    default=False, help="Do not import shunting signals")
    op.add_argument("--maindir-oneway", action="store_true", dest="mainDirOneway",
                    default=False, help="import tracks with mainDir 'up' or 'down' only in that direction "
                    "(by default mainDir is only the preferred direction and both directions are imported)")
    op.add_argument("--dir-unknown", dest="dirUnknown",
                    default='up', help="direction used with --maindir-oneway when mainDir is not set or unknown")
    op.add_argument("--routingTypes", default="4,2,0",
                    help="comma-separated routingType values for preferred, unknown, and unpreferred directions")
    op.add_argument("--all-params", action="store_true", dest="allParams",
                    default=False, help="store additional params in exported objects")
    op.add_argument("--stop-reversals", action="store_true", dest="stopReversals",
                    default=False, help="Permit reversals at all stops")
    op.add_argument("--no-crossings", action="store_true", dest="noCrossings",
                    default=False, help="Do not split tracks at crossings")
    op.add_argument("--no-signals", action="store_true", dest="noSignals",
                    default=False, help="Do not split tracks at signals")
    op.add_argument("--no-speedchanges", action="store_true", dest="noSpeeds",
                    default=False, help="Do not split tracks at speed changes")
    op.add_argument("--detectors", action="store_true",
                    default=False, help="write instant induction loops at train detectors")
    op.add_argument("--train-category", dest="trainCategory",
                    help="use the speed of the given train category from the infraAttributes referenced by "
                    "speedChange/@profileRef (use 'max' for the maximum of all defined categories)")
    op.add_argument("--test-config", action="store_true", category="output", default=False, dest="testConfig",
                    help="Generate random traffic and a sumocfg for testing the network")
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
    if not math.isfinite(options.roadLength) or options.roadLength <= 0:
        print("Error: --road-length must be a positive finite number.", file=sys.stderr)
        sys.exit(1)
    options.routingTypes = [value.strip() for value in options.routingTypes.split(",")]
    if len(options.routingTypes) != 3 or not all(options.routingTypes):
        print("Error: --routingTypes requires three non-empty comma-separated values.", file=sys.stderr)
        sys.exit(1)
    options.statusList = [s.strip() for s in options.states.split(",")]
    options.when = parseWhen(options.date)
    options.opPeriods = None  # read on demand
    options.net = options.basename + ".net.xml"
    options.edg = options.basename + ".edg.xml"
    options.nod = options.basename + ".nod.xml"
    options.con = options.basename + ".con.xml"
    options.explicitCon = options.basename + ".explicit.con.xml"
    options.poi = options.basename + ".poi.xml"
    options.det = options.basename + ".det.add.xml"
    options.ocp_taz = options.basename + "_ocp.taz.xml"
    options.stp = options.basename + "_stop.add.xml"
    options.stp_unsplit = options.basename + "_unsplit_stop.add.xml"
    options.lines_taz = options.basename + "_lines.taz.xml"
    options.sumocfg = options.basename + ".sumocfg"
    if os.name == "nt":
        # selfmade wildcard expansion which is not done by Windows cmd
        options.infile = sum([glob.glob(f) for f in options.infile], [])

    error = railml_common.checkInput(options.infile, set(["infrastructure", "tracks"]))
    if error:
        print("Error: " + error, file=sys.stderr)
        sys.exit(1)
    railml_common.validateInput(options)

    if not options.noShunting:
        IMPORTED_SIGNALS.append('shunting')
    return options


TRANSFORMERS = {}


def getEPSGCode(value):
    codes = re.findall(r"\d+", value or "")
    return codes[-1] if codes else None


def applyTrackCRS(track, defaults, warn=True):
    refs = {ref.ref for group in (track.infraAttrGroupRefs or []) for ref in (group.infraAttrGroupRef or [])}
    refs.add(track.infraAttrGroupRef)
    codes = {defaults[ref] for ref in refs if ref in defaults}
    if warn and len(codes) > 1:
        print("Warning: Conflicting default coordinate systems on track '%s'." % track.id, file=sys.stderr)
    if len(codes) != 1:
        return
    code = codes.pop()
    elements = [track]
    while elements:
        element = elements.pop()
        if element.name == "geoCoord" and not element.epsgCode:
            element.setAttribute("epsgCode", code)
        elements.extend(element.getChildList())


def getLonLat(geoCoord):
    """returns (lon, lat), by default coord is "lat lon" in WGS84, otherwise epsgCode defines the (projected) CRS"""
    coord = geoCoord.coord.split()
    epsg = getEPSGCode(geoCoord.epsgCode)
    if epsg is None or epsg == "4326":
        return float(coord[1]), float(coord[0])
    if epsg not in TRANSFORMERS:
        TRANSFORMERS[epsg] = pyproj.Transformer.from_crs("EPSG:%s" % epsg, "EPSG:4326")
    # coord is given in the axis order of the CRS and the result is in the axis order of EPSG:4326 (lat, lon)
    lat, lon = TRANSFORMERS[epsg].transform(float(coord[0]), float(coord[1]))
    return lon, lat


def writeCoord(coord):
    return '%.9g,%.9g' % coord if len(coord) == 2 else '%.9g,%.9g,%.9g' % coord


def getClosest(posCoords, coord, pos2):
    """find a coordinate in posCoords that is close to pos2 but unequal to coord"""
    best = None
    bestDist = 1e100
    for pos, coordCand in posCoords:
        dist = abs(pos - pos2)
        if dist < bestDist and coordCand != coord:
            bestDist = dist
            best = coordCand
    return best


def rotLonLat(useGeo, center, coord2, length, rotSign, angle=90):
    proj = pyproj.Proj(projparams="+proj=merc") if useGeo else lambda *args, **kwargs: args
    xc, yc = proj(*center)
    x2, y2 = proj(*coord2)
    x = x2 - xc
    y = y2 - yc
    oldLength = math.sqrt(x*x + y * y)
    factor = length / oldLength
    if angle == 90:
        rot = [y * rotSign * factor, -x * rotSign * factor]
    else:
        sinAngle = math.sin(math.radians(angle))
        cosAngle = math.cos(math.radians(angle))
        rot = [(x * cosAngle + y * sinAngle) * rotSign * factor,
               (y * cosAngle - x * sinAngle) * rotSign * factor]
    return proj(rot[0] + xc, rot[1] + yc, inverse=True)


def parseWhen(spec):
    """returns the (start, end) of the time window selected by --date or None"""
    if not spec:
        return None
    for fmt, whole in (("%Y%m%d", True), ("%Y-%m-%d", True), ("%Y%m%dT%H:%M:%S", False), ("%Y%m%dT%H:%M", False),
                       ("%Y-%m-%dT%H:%M:%S", False), ("%Y-%m-%dT%H:%M", False)):
        try:
            start = datetime.strptime(spec, fmt)
        except ValueError:
            continue
        return (start, start + timedelta(days=1) if whole else start)
    return None


def readOperatingPeriods(options):
    """returns id -> list of the days on which an operating period starts"""
    periods = dict()
    for op in railml_common.parseOperatingPeriods(options.infile):
        if op.bitMask:
            periods[op.id] = [op.startDate + timedelta(days=i) for i, b in enumerate(op.bitMask) if b == '1']
        else:
            periods[op.id] = [op.startDate + timedelta(days=i) for i in range((op.endDate - op.startDate).days + 1)]
    return periods


def parseTimeOfDay(value, default):
    if not value:
        return default
    h, m, s = (value.split(":") + ["0", "0"])[:3]
    return timedelta(hours=int(h), minutes=int(m), seconds=int(float(s[:2] or 0)))


def isApplicable(state, options):
    """checks whether the state is valid in the time window selected by --date (always true without it)"""
    if options.when is None:
        return not (state.startDateTime or state.endDateTime or state.operatingPeriodRef)
    windowStart, windowEnd = options.when
    intervals = [(datetime.min, datetime.max)]
    if state.startDateTime or state.endDateTime:
        try:
            start = datetime.fromisoformat(state.startDateTime[:19]) if state.startDateTime else datetime.min
            end = datetime.fromisoformat(state.endDateTime[:19]) if state.endDateTime else datetime.max
            intervals = [(start, end)]
        except ValueError:
            print("Ignoring invalid time '%s' - '%s' of state '%s'." %
                  (state.startDateTime, state.endDateTime, state.id), file=sys.stderr)
    if state.operatingPeriodRef:
        if options.opPeriods is None:
            options.opPeriods = readOperatingPeriods(options)
        days = options.opPeriods.get(state.operatingPeriodRef)
        if days is not None:
            startTime = parseTimeOfDay(state.startTime, timedelta(0))
            endTime = parseTimeOfDay(state.endTime, timedelta(days=1))
            offset = timedelta(days=int(state.endDayOffset or 0))
            intervals = [(max(d + startTime, i[0]), min(d + offset + endTime, i[1]))
                         for d in days for i in intervals]
    for start, end in intervals:
        if windowStart == windowEnd:
            if start <= windowStart <= end:
                return True
        elif start < windowEnd and windowStart < end:
            return True
    return False


def getStates(elem, options):
    """returns the states of an element that are valid for --date as (whole element states, partial states);
    partial states restrict the element to a section (from/to)"""
    whole = []
    partial = []
    for states in getattr(elem, "states", None) or []:
        for state in states.state or []:
            if not isApplicable(state, options):
                continue
            if getattr(state, "from") or state.to:
                partial.append(state)
            else:
                whole.append(state)
    return whole, partial


def isEnabled(state, options):
    return state.disabled not in ("true", "1") and (state.status is None or state.status in options.statusList)


def isActive(elem, options):
    """checks the states of an element (elements without applicable states are operational);
    an element with several states is imported if at least one of them is selected"""
    whole, _ = getStates(elem, options)
    for state in whole:
        if state.disabled in ("true", "1"):
            return False
    return not whole or any(isEnabled(s, options) for s in whole)


def isClosed(closures, startOffset, start, end):
    """checks whether the edge piece from start to end (relative to the edge start) lies in a closed section"""
    mid = (start + end) / 2 + startOffset
    return any(a <= mid <= b for a, b in closures)


def getClosures(track, options):
    """returns the sections (from pos, to pos) of the track that are closed by partial states"""
    _, partial = getStates(track, options)
    closures = []
    begin = float(track.trackTopology[0].trackBegin[0].pos)
    end = float(track.trackTopology[0].trackEnd[0].pos)
    for state in partial:
        if isEnabled(state, options):
            continue
        start = getattr(state, "from")
        stop = state.to
        a = max(begin, float(start[0].pos)) if start and start[0].pos is not None else begin
        b = min(end, float(stop[0].pos)) if stop and stop[0].pos is not None else end
        if a < b:
            closures.append((a, b))
    return closures


def parseTracks(infile, options):
    for track in parse(infile, 'track', ignoreXmlns=True):
        if isActive(track, options):
            yield track
        elif options.verbose:
            print("Skipping inactive track '%s'." % track.id)


def hasGeoData(options):
    for track in parseTracks(options.infile[0], options):
        return (track.trackElements is not None
                and track.trackElements[0].geoMappings is not None
                and track.trackElements[0].geoMappings[0].geoMapping is not None
                and track.trackElements[0].geoMappings[0].geoMapping[0].geoCoord is not None
                and track.trackElements[0].geoMappings[0].geoMapping[0].geoCoord[0].coord is not None)


def interpolateCoordinate(posCoords, pos):
    previousPos, previousCoord = posCoords[0]
    if pos <= previousPos:
        return previousCoord
    for nextPos, nextCoord in posCoords[1:]:
        if pos <= nextPos:
            fraction = (pos - previousPos) / (nextPos - previousPos) if nextPos > previousPos else 0
            return tuple(start + fraction * (end - start) for start, end in zip(previousCoord, nextCoord))
        previousPos, previousCoord = nextPos, nextCoord
    return previousCoord


def getCoordinate(element, scale, useGeo, trackOffset, vis=None, posCoords=()):
    if useGeo:
        if element.geoCoord:
            return getLonLat(element.geoCoord[0])
        if not posCoords:
            return None
        return interpolateCoordinate(posCoords, float(element.pos))
    if vis is not None:
        if element.id in vis:
            return vis[element.id]
        if not posCoords:
            return None
        # elements without a visualization are placed along the drawn track
        pos = element.absPos if element.absPos is not None else element.pos
        return interpolateCoordinate(posCoords, float(pos) * scale)
    xOffset, yOffset, kilometrageSign = trackOffset
    if element.absPos is None:
        element.absPos = xOffset + kilometrageSign * float(element.pos)
    return float(element.absPos) * scale, yOffset


def findXOffset(elem, kilometrageSign):
    if elem.absPos and elem.pos:
        return float(elem.absPos) - kilometrageSign * float(elem.pos)
    for child in elem.getChildList():
        result = findXOffset(child, kilometrageSign)
        if result is not None:
            return result
    return None


def computeTrackOffsets(options, trackRelations):
    """compute abstract geometry in case the data does not provide any positions"""
    if options.verbose:
        sys.stdout.write("Computing track offsets")

    # compute distinct track groups to separate them (on the y-axis)
    trackGroups = dict()
    trackIndices = dict()  # track -> index
    for infile in options.infile:
        for track in parseTracks(infile, options):
            trackGroups[track.id] = len(trackGroups)

    for track, rels in trackRelations.items():
        connected = set()
        for side in rels:
            for t in side:
                connected.add(t)

        if track not in trackGroups:
            continue
        group = trackGroups[track]
        toMerge = set([trackGroups[t] for t in connected if t in trackGroups])
        for t, g in trackGroups.items():
            if g in toMerge:
                trackGroups[t] = group

    # normalize groups to a sequential range
    relabel = dict([(g, i) for i, g in enumerate(sorted(list(set(trackGroups.values()))))])
    for t, g in trackGroups.items():
        trackGroups[t] = relabel[g]

    groups = defaultdict(list)  # groupIndex -> tracks
    for t, g in trackGroups.items():
        groups[g].append(t)

    for g, tracks in groups.items():
        tracks.sort()
        trackIndices[tracks[0]] = 0
        unknown = set(tracks[1:])
        # prefer finding indices via straight connection before looking at ambiguous side tracks
        onlyStraight = True
        while unknown:
            foundOne = False
            for t in sorted(unknown):
                index = findIndex(t, trackRelations, trackIndices, onlyStraight)
                if index is not None:
                    trackIndices[t] = index
                    unknown.remove(t)
                    foundOne = True
                    break
            if not foundOne and not onlyStraight:
                # no relation to a known track, start a new index to guarantee termination
                t = min(unknown)
                trackIndices[t] = 0
                unknown.remove(t)
            onlyStraight = foundOne

        # print('trackRelations')
        # print('\n'.join(map(str, trackRelations.items())))
        # print('trackIndices')
        # print('\n'.join(map(str, trackIndices.items())))

    trackOffsets = dict()
    for infile in options.infile:
        for track in parseTracks(infile, options):
            trackBegin = track.trackTopology[0].trackBegin[0]
            kilometrageSign = -1 if trackBegin.absDir == 'falling' else 1
            trackOffset = (findXOffset(track, kilometrageSign) or 0,
                           options.minorOffset * trackIndices[track.id] +
                           options.majorOffset * trackGroups[track.id], kilometrageSign)
            trackOffsets[track.id] = trackOffset

    # print('\n'.join(map(str, trackOffsets.items())))
    if options.verbose:
        sys.stdout.write(": %s distinct parts\n" % len(groups))
    return trackOffsets


def findIndex(t, trackRelations, trackIndices, onlyStraight):
    pred, succ, left, right = trackRelations[t]
    for t2 in pred + succ:
        if t2 in trackIndices:
            pred2, succ2, left2, right2 = trackRelations[t2]
            if t in pred2 + succ2:
                return trackIndices[t2]
            elif t in left2:
                return trackIndices[t2] + 1
            elif t in right2:
                return trackIndices[t2] - 1
            else:
                print("Ambiguous track ordering for '%s' and '%s'" % (t, t2), file=sys.stderr)
                return trackIndices[t2]

    if onlyStraight:
        return None
    for t2 in left:
        if t2 in trackIndices:
            return trackIndices[t2] - 1
    for t2 in right:
        if t2 in trackIndices:
            return trackIndices[t2] + 1
    return None


def getTerminalConnection(track, terminal, con2Node):
    """returns the connection that joins the end of a track with other tracks (directly or via a switch or
       crossing at the same position)"""
    if terminal.connection and terminal.connection[0].id in con2Node:
        return terminal.connection[0]
    connections = track.trackTopology[0].connections
    for elems in ([connections[0].switch, connections[0].crossing] if connections else []):
        for elem in elems or []:
            if float(elem.pos) == float(terminal.pos):
                for c in elem.connection:
                    if c.id in con2Node:
                        return c
    return None


def computeNodePositions(options, trackOffsets):
    nodePositions = dict()
    for infile in options.infile:
        for track in parseTracks(infile, options):
            trackBegin = track.trackTopology[0].trackBegin[0]
            trackEnd = track.trackTopology[0].trackEnd[0]
            for elem in [trackBegin, trackEnd]:
                nodePositions[elem.id] = getCoordinate(elem, options.scale, False, trackOffsets[track.id])
            if track.trackTopology[0].connections:
                if track.trackTopology[0].connections[0].switch:
                    for switch in track.trackTopology[0].connections[0].switch:
                        nodePositions[switch.id] = getCoordinate(switch, options.scale, False, trackOffsets[track.id])
                if track.trackTopology[0].connections[0].crossing:
                    for crossing in track.trackTopology[0].connections[0].crossing:
                        nodePositions[crossing.id] = getCoordinate(
                            crossing, options.scale, False, trackOffsets[track.id])
    return nodePositions


def parseOCPs(options, geographicOCPs=None):
    ocps = dict()  # id -> (code, name, type, parent)
    ocpTracks = dict()  # id -> referenced track IDs
    stops = set()
    for infile in options.infile:
        for ocpTT in parse(infile, "ocpTT", ignoreXmlns=True):
            if ocpTT.ocpType == 'stop':
                stops.add(ocpTT.ocpRef)

    for infile in options.infile:
        for ocp in parse(infile, "ocp", ignoreXmlns=True):
            ocpType = None
            if ocp.propOperational:
                ocpType = ocp.propOperational[0].operationalType
            if ocpType is None and ocp.id in stops:
                ocpType = 'stoppingPoint'
            ocps[ocp.id] = (ocp.code, ocp.attr_name, ocpType, ocp.parentOcpRef)
            if geographicOCPs is not None and ocp.geoCoord:
                geographicOCPs[ocp.id] = getLonLat(ocp.geoCoord[0])
            ocpTracks[ocp.id] = {ref.ref for equipment in (ocp.propEquipment or [])
                                 for ref in (equipment.trackRef or []) if ref.ref}
    return ocps, ocpTracks


def parseInfraAttributes(options):
    """Read speed profiles and geographic coordinate defaults from referenced infrastructure groups."""
    profiles = dict()  # infraAttributes id -> {trainCategory: vMax}
    coordinateSystems = defaultdict(dict)  # input file -> {infraAttributes id: EPSG code}
    for infile in options.infile:
        for ia in parse(infile, 'infraAttributes', ignoreXmlns=True):
            code = getEPSGCode(ia.epsgCode[0].default) if ia.epsgCode else None
            if code is not None:
                coordinateSystems[infile][ia.id] = code
            if ia.speeds and ia.speeds[0].speed:
                for speed in ia.speeds[0].speed:
                    category = speed.trainCategory or speed.etcsTrainCategory
                    if category is not None and speed.vMax not in (None, "end"):
                        profiles.setdefault(ia.id, dict())[category] = float(speed.vMax)
    if options.trainCategory and options.trainCategory != "max":
        categories = set([c for speeds in profiles.values() for c in speeds])
        if options.trainCategory not in categories:
            print("Warning: train category '%s' is not defined in any speed profile (known: %s)" %
                  (options.trainCategory, ', '.join(sorted(categories))), file=sys.stderr)
    return profiles, coordinateSystems


def getCategorySpeed(options, categorySpeeds):
    """return the speed for the selected train category or None"""
    if options.trainCategory == "max":
        return max(categorySpeeds.values())
    return categorySpeeds.get(options.trainCategory)


def getGeoMappings(track):
    if track.trackElements and track.trackElements[0].geoMappings:
        return track.trackElements[0].geoMappings[0].geoMapping or []
    return []


def parseConnections(options, macroLocations=None, coordinateSystems=None):
    if options.verbose:
        sys.stdout.write("Parsing connections")

    node2prio = dict()
    cons = []  # (node, cID, cRef)
    con2Track = dict()  # con -> (track, relation)
    con2End = dict()  # con -> (track, "begin" | "end") for connections at the end of a track
    conRefs = dict()  # con -> ref
    endTerminalCon = dict()  # (track, "begin" | "end") -> cID of trackBegin/trackEnd connection
    switchBranchOrientation = dict()  # cID -> (track, "begin" | "end", orientation)
    midCons = dict()  # cID -> (track, element id, kind, orientation, passable, crossing type) within a track
    midNodes = set()
    crossingCons = set()  # connections of crossings
    blocked = set()  # connections with passable="false"
    options.switchSpeeds = {}  # connection id -> maximum turnout speed in km/h
    doubleCrossings = []  # per doubleSwitchCrossing at a track end: (own end, referenced connections)
    crossingThrough = []  # per simple(Switch)Crossing at a track end: connections to the crossing track

    PRED = 0
    SUCC = 1
    LEFT = 2
    RIGHT = 3

    def getRelation(c, nodeID, trackBegin, trackEnd):
        if c.course == "left":
            return LEFT
        if c.course == "right":
            return RIGHT
        if nodeID == trackBegin.id:
            return PRED
        if nodeID == trackEnd.id:
            return SUCC
        return RIGHT

    for infile in options.infile:
        defaultCRS = coordinateSystems.get(infile) if macroLocations is not None and coordinateSystems else None
        for track in parseTracks(infile, options):
            trackBegin = track.trackTopology[0].trackBegin[0]
            trackEnd = track.trackTopology[0].trackEnd[0]

            if defaultCRS and (trackBegin.macroscopicNode or trackEnd.macroscopicNode):
                # Macro station coordinates must use the same CRS as the later track geometry pass.
                applyTrackCRS(track, defaultCRS, warn=False)
            prio = 1 if track.type == "mainTrack" else 0
            node2prio[trackBegin.id] = prio
            node2prio[trackEnd.id] = prio
            for terminal in [trackBegin, trackEnd]:
                if macroLocations is not None and terminal.macroscopicNode:
                    mappings = getGeoMappings(track)
                    if terminal.geoCoord:
                        geo = terminal.geoCoord
                    elif mappings:
                        geo = mappings[0 if terminal == trackBegin else -1].geoCoord
                    else:
                        geo = None
                    if geo:
                        macroLocations[terminal.macroscopicNode[0].ocpRef].append(getLonLat(geo[0]))
                if terminal.connection:
                    c = terminal.connection[0]
                    cons.append((terminal.id, c.id, c.ref))
                    con2Track[c.id] = (track.id, PRED if terminal == trackBegin else SUCC)
                    con2End[c.id] = (track.id, "begin" if terminal == trackBegin else "end")
                    conRefs[c.id] = c.ref
                    endTerminalCon[con2End[c.id]] = c.id

            if track.trackTopology[0].connections:
                if track.trackTopology[0].connections[0].switch:
                    for switch in track.trackTopology[0].connections[0].switch:
                        node2prio[switch.id] = prio
                        for c in switch.connection:
                            if c.passable == "false":
                                blocked.add(c.id)
                            if c.maxSpeed is not None:
                                options.switchSpeeds[c.id] = float(c.maxSpeed)
                            if float(switch.pos) == float(trackBegin.pos):
                                nodeID = trackBegin.id
                            elif float(switch.pos) == float(trackEnd.pos):
                                nodeID = trackEnd.id
                            else:
                                nodeID = switch.id
                            cons.append((nodeID, c.id, c.ref))
                            # a straight connection at a track end continues the track and must not shift it sideways
                            con2Track[c.id] = (track.id, getRelation(c, nodeID, trackBegin, trackEnd))
                            conRefs[c.id] = c.ref
                            if nodeID == trackBegin.id:
                                con2End[c.id] = (track.id, "begin")
                                switchBranchOrientation[c.id] = (track.id, "begin", c.orientation)
                            elif nodeID == trackEnd.id:
                                con2End[c.id] = (track.id, "end")
                                switchBranchOrientation[c.id] = (track.id, "end", c.orientation)
                            else:
                                midNodes.add(switch.id)
                                midCons[c.id] = (track.id, switch.id, "switch", c.orientation, c.passable, None)
                if track.trackTopology[0].connections[0].crossing:
                    for crossing in track.trackTopology[0].connections[0].crossing:
                        notPassable = [c.id for c in crossing.connection if c.passable == "false"]
                        blocked.update(notPassable)
                        crossingCons.update(c.id for c in crossing.connection)
                        if float(crossing.pos) in (float(trackBegin.pos), float(trackEnd.pos)):
                            if crossing.type == "simpleCrossing" and len(notPassable) > 1:
                                crossingThrough.append(notPassable)
                            elif crossing.type == "simpleSwitchCrossing" and len(crossing.connection) > 1:
                                crossingThrough.append([c.id for c in crossing.connection])
                        if crossing.type == "doubleSwitchCrossing" and crossing.connection:
                            if float(crossing.pos) == float(trackBegin.pos):
                                doubleCrossings.append(((track.id, "begin"), [c.ref for c in crossing.connection]))
                            elif float(crossing.pos) == float(trackEnd.pos):
                                doubleCrossings.append(((track.id, "end"), [c.ref for c in crossing.connection]))
                        for c in crossing.connection:
                            if float(crossing.pos) == float(trackBegin.pos):
                                crossingID = trackBegin.id
                            elif float(crossing.pos) == float(trackEnd.pos):
                                crossingID = trackEnd.id
                            else:
                                crossingID = crossing.id
                            node2prio[crossingID] = prio
                            cons.append((crossingID, c.id, c.ref))
                            # a straight connection at a track end continues the track and must not shift it sideways
                            con2Track[c.id] = (track.id, getRelation(c, crossingID, trackBegin, trackEnd))
                            conRefs[c.id] = c.ref
                            if crossingID == trackBegin.id:
                                con2End[c.id] = (track.id, "begin")
                            elif crossingID == trackEnd.id:
                                con2End[c.id] = (track.id, "end")
                            else:
                                midNodes.add(crossingID)
                                midCons[c.id] = (track.id, crossing.id, "crossing", c.orientation, c.passable,
                                                 crossing.type)

    id2node = dict()
    for node, cID, cRef in cons:
        id2node[cID] = node
    # connections to skipped tracks are dropped
    cons = [c for c in cons if c[2] in id2node]

    adjacent = {node: [] for node, _, _ in cons}
    for node, _, cRef in cons:
        refNode = id2node[cRef]
        adjacent[node].append(refNode)
        adjacent[refNode].append(node)

    canonical = {}
    for start in adjacent:
        if start in canonical:
            continue
        members = [start]
        canonical[start] = start
        # Extend the worklist as new members are discovered.
        for node in members:
            for neighbor in adjacent[node]:
                if neighbor not in canonical:
                    canonical[neighbor] = start
                    members.append(neighbor)
        representative = min(members, key=lambda node: (node not in midNodes, -node2prio[node], node))
        for node in members:
            canonical[node] = representative

    con2node = {cID: canonical[node] for node, cID, _ in cons}

    trackRelations = defaultdict(lambda: [[], [], [], []])  # trackID -> ([pred], [succ], [left, ...], [right, ...])
    for node, cID, cRef in cons:
        track, relation = con2Track[cID]
        track2, relation2 = con2Track[cRef]
        # print("node=%s cID=%s cRef=%s track=%s relation=%s track2=%s relation2=%s"
        #  % (node, cID, cRef, track, relation, track2, relation2))
        trackRelations[track][relation].append(track2)

    if options.verbose:
        sys.stdout.write(": %s\n" % len(cons))

    # print('\n'.join(map(str, trackRelations.items())))
    return (con2node, trackRelations, con2End, conRefs, endTerminalCon, switchBranchOrientation, midCons, blocked,
            crossingThrough, doubleCrossings, crossingCons)


def resolveEndpoint(cID, con2End, conRefs, endTerminalCon, switchBranchOrientation):
    """Resolve the effective (trackID, 'begin' | 'end') that a connection attaches to,
       accounting for switches located at trackBegin or trackEnd."""
    if cID in switchBranchOrientation:
        trackID, end, orientation = switchBranchOrientation[cID]
        # An outgoing switch at trackBegin (or incoming switch at trackEnd) points away from
        # this track's interior, so the branch connects to the adjacent track meeting this end.
        if (end == "begin" and orientation == "outgoing") or (end == "end" and orientation == "incoming"):
            termCon = endTerminalCon.get((trackID, end))
            if termCon is not None and termCon in conRefs and conRefs[termCon] in con2End:
                return con2End[conRefs[termCon]]
            return None
    return con2End.get(cID)


def getSwitchSpeed(switchSpeeds, connectionID, reverseID):
    """Use the speed from this side of the connection, with the other side as a fallback."""
    return switchSpeeds.get(connectionID, switchSpeeds.get(reverseID))


def writeExplicitConnections(options, trackEnds, con2End, conRefs, endTerminalCon, switchBranchOrientation,
                             midCons, splitIdOf, splitEdges, blocked, crossingThrough,
                             doubleCrossings, crossingCons):
    """write the connections that are declared by railML (track ends linked via connection/@ref)
       so that netconvert does not need to guess them"""
    switchSpeeds = options.switchSpeeds
    movements = {}

    def addConnection(fromID, toID, speed=None):
        if fromID is None or toID is None or fromID == toID:
            return
        pair = (fromID, toID)
        previous = movements.get(pair)
        if previous is None or (speed is not None and speed < previous):
            movements[pair] = speed

    done = set()
    with sumolib.openz(options.explicitCon, 'w') as fexp:
        sumolib.writeXMLHeader(fexp, root="connections", options=options)
        for cID, ref in sorted(conRefs.items()):
            if cID not in con2End or ref not in con2End or frozenset([cID, ref]) in done:
                continue
            if cID in blocked or ref in blocked:
                continue
            done.add(frozenset([cID, ref]))
            endA = resolveEndpoint(cID, con2End, conRefs, endTerminalCon, switchBranchOrientation)
            endB = resolveEndpoint(ref, con2End, conRefs, endTerminalCon, switchBranchOrientation)
            a = trackEnds.get(endA)
            b = trackEnds.get(endB)
            # tracks that are not joined at one node are connected by jump edges
            if a is None or b is None or a[0] != b[0]:
                continue
            # the legs of a crossing are only used between the two sides of the crossing
            if (cID in crossingCons or ref in crossingCons) and endA[1] == endB[1]:
                continue
            addConnection(a[1], b[2], getSwitchSpeed(switchSpeeds, cID, ref))
            addConnection(b[1], a[2], getSwitchSpeed(switchSpeeds, ref, cID))
        # a simple (switch) crossing at a track end: the tracks linked from the crossing (not passable for a
        # simple crossing) pass straight through the crossing
        for cIDs in crossingThrough:
            ends = [resolveEndpoint(conRefs.get(c), con2End, conRefs, endTerminalCon, switchBranchOrientation)
                    for c in cIDs]
            for i, endA in enumerate(ends):
                for endB in ends[i + 1:]:
                    if endA is None or endB is None or endA[1] == endB[1]:
                        continue
                    a = trackEnds.get(endA)
                    b = trackEnds.get(endB)
                    if a is None or b is None or a[0] != b[0]:
                        continue
                    for (_, inA, _), (_, _, outB) in ((a, b), (b, a)):
                        addConnection(inA, outB)
        # a double slip at a track end: every track end on the one side connects to every track end on the other
        for ownEnd, refs in doubleCrossings:
            terminal = conRefs.get(endTerminalCon.get(ownEnd))
            ends = [ownEnd] + [resolveEndpoint(r, con2End, conRefs, endTerminalCon, switchBranchOrientation)
                               for r in refs + ([terminal] if terminal else [])]
            infos = [(e, trackEnds.get(e)) for e in ends if trackEnds.get(e) is not None]
            for (endA, a), (endB, b) in itertools.permutations(infos, 2):
                if endA[1] == "end" and endB[1] == "begin" and a[0] == b[0]:
                    for inID, outID in ((a[1], b[2]), (b[1], a[2])):
                        addConnection(inID, outID)
        addMidTrackConnections(addConnection, trackEnds, con2End, conRefs, endTerminalCon, switchBranchOrientation,
                               midCons, splitIdOf, splitEdges, switchSpeeds)
        for (fromID, toID), speed in movements.items():
            speedValue = formatSpeed(speed)
            speedAttr = " speed=%s" % quoteattr(speedValue) if speedValue is not None else ""
            fexp.write('    <connection from="%s" to="%s" fromLane="0" toLane="0"%s/>\n' % (
                fromID, toID, speedAttr))
        fexp.write("</connections>\n")


def addMidTrackConnections(addConnection, trackEnds, con2End, conRefs, endTerminalCon, switchBranchOrientation,
                           midCons, splitIdOf, splitEdges, switchSpeeds):
    """Add the connections of switches and crossings that are located within a track."""

    def edges(trackID, sId):
        return splitEdges.get((trackID, sId), {})

    def straight(trackID, sId):
        for pair in edges(trackID, sId).values():
            addConnection(*pair)

    # the track ends that are linked to a crossing form the crossing track and pass straight through the crossing
    crossingEnds = defaultdict(list)
    for cID, (trackID, elemID, kind, _, _, _) in sorted(midCons.items()):
        if kind == "crossing" and conRefs.get(cID) not in midCons:
            crossingEnds[(trackID, elemID)].append(conRefs.get(cID))
    for (trackID, elemID), refs in crossingEnds.items():
        sId = splitIdOf.get((trackID, elemID))
        ends = [trackEnds.get(resolveEndpoint(r, con2End, conRefs, endTerminalCon, switchBranchOrientation))
                for r in refs]
        ends = [e for e in ends if e is not None and e[0] == sId]
        for i, (_, inA, _) in enumerate(ends):
            for j, (_, _, outB) in enumerate(ends):
                if i != j:
                    addConnection(inA, outB)

    for cID, (trackID, elemID, kind, orientation, passable, crossingType) in sorted(midCons.items()):
        sId = splitIdOf.get((trackID, elemID))
        a = edges(trackID, sId)
        if sId is None or not a:
            continue
        straight(trackID, sId)
        ref = conRefs.get(cID)
        if passable == "false" or ref is None:
            continue
        # edges of the other track that meet at the split node
        if ref in midCons:
            if kind != "crossing" or crossingType == "simpleCrossing":
                continue
            trackB, elemB = midCons[ref][:2]
            sIdB = splitIdOf.get((trackB, elemB))
            straight(trackB, sIdB)
            b = edges(trackB, sIdB)
            bUpIn, bUpOut = b.get('up', (None, None))
            bDownIn, bDownOut = b.get('down', (None, None))
        else:
            end = resolveEndpoint(ref, con2End, conRefs, endTerminalCon, switchBranchOrientation)
            node, bIn, bOut = trackEnds.get(end, (None, None, None))
            if node != sId:
                continue
            if kind == "crossing" and crossingType not in ("simpleSwitchCrossing", "doubleSwitchCrossing"):
                continue
            bUpIn, bUpOut, bDownIn, bDownOut = bIn, bOut, bIn, bOut
        aUpIn, aUpOut = a.get('up', (None, None))
        aDownIn, aDownOut = a.get('down', (None, None))
        forwardSpeed = getSwitchSpeed(switchSpeeds, cID, ref)
        reverseSpeed = getSwitchSpeed(switchSpeeds, ref, cID)
        if orientation == "incoming":
            addConnection(bUpIn, aUpOut, reverseSpeed)
            addConnection(aDownIn, bDownOut, forwardSpeed)
        else:
            addConnection(aUpIn, bUpOut, forwardSpeed)
            addConnection(bDownIn, aDownOut, reverseSpeed)
        if kind == "crossing" and crossingType == "doubleSwitchCrossing":
            addConnection(bUpIn, aUpOut, reverseSpeed)
            addConnection(aDownIn, bDownOut, forwardSpeed)
            addConnection(aUpIn, bUpOut, forwardSpeed)
            addConnection(bDownIn, aDownOut, reverseSpeed)


def isBufferStop(pos, track):
    for elem in [track.trackTopology[0].trackBegin[0],
                 track.trackTopology[0].trackEnd[0]]:
        if float(elem.pos) == pos and elem.bufferStop:
            return True
    return False


def writeParam(f, key, value):
    """write a param element unless the value is missing"""
    if value is not None:
        f.write('        <param key=%s value=%s/>\n' % (quoteattr(key), quoteattr(str(value))))


def findSplits(options, track, posCoords, crossingEdges, fpoi, fnod, useGeo, trackOffset, poiAttrs, crossingIDs,
               vis, signalDir, speedChanges, splitIdOf, elementNames, crossingRoadNodes):
    splits = []
    # switches and crossings are referenced as nodes by connections of other tracks
    nodeSplits = set()
    # split at switches and track-crossings
    beginPos = float(track.trackTopology[0].trackBegin[0].pos)
    endPos = float(track.trackTopology[0].trackEnd[0].pos)
    if track.trackTopology[0].connections:
        if track.trackTopology[0].connections[0].switch:
            for switch in track.trackTopology[0].connections[0].switch:
                switchPos = float(switch.pos)
                if switchPos != beginPos and switchPos != endPos:
                    splits.append((switchPos, switch.id, ""))
                    nodeSplits.add(switch.id)
                    splitIdOf[(track.id, switch.id)] = switch.id

                coord = getCoordinate(switch, options.scale, useGeo, trackOffset, vis)
                if coord is not None:
                    fpoi.write('    <poi id="%s" %s="%s" %s="%s" type="switch" %s/>\n' %
                               (switch.id, poiAttrs[0], coord[0], poiAttrs[1], coord[1], markerStyle("switch")))

        if track.trackTopology[0].connections[0].crossing:
            for crossing in track.trackTopology[0].connections[0].crossing:
                connectionIDs = crossingKey(crossing)
                if connectionIDs not in crossingIDs:
                    crossingIDs[connectionIDs] = crossing.id
                crossingID = crossingIDs[connectionIDs]
                splits.append((float(crossing.pos), crossingID, ""))
                nodeSplits.add(crossingID)
                splitIdOf[(track.id, crossing.id)] = crossingID

                coord = getCoordinate(crossing, options.scale, useGeo, trackOffset, vis)
                if coord is not None:
                    fpoi.write('    <poi id="%s" %s="%s" %s="%s" type="crossing:%s" %s/>\n' %
                               (crossing.id, poiAttrs[0], coord[0], poiAttrs[1], coord[1], crossing.type,
                                markerStyle("crossing")))

    # split at the ends of closed sections
    for i, (a, b) in enumerate(getClosures(track, options)):
        for suffix, pos in (("from", a), ("to", b)):
            if pos != beginPos and pos != endPos:
                splits.append((pos, "%s_closed%s_%s" % (track.id, i, suffix), ""))

    # split at speedChanges (the speed per direction is written later, see setSpeed)
    if (track.trackElements and track.trackElements[0].speedChanges
            and track.trackElements[0].speedChanges[0].speedChange):
        validChanges = defaultdict(dict)  # dir -> pos -> (speedChange, categorySpeeds)
        # process in driving direction so that the first profileRef of each direction is the one at its start
        for speedChange in sorted(track.trackElements[0].speedChanges[0].speedChange,
                                  key=lambda sc: -float(sc.pos) if sc.dir == 'down' else float(sc.pos)):
            if not isActive(speedChange, options):
                continue
            if speedChange.dir is None:
                print("Warning: Ignoring speedChange '%s' on track '%s' because it has no direction."
                      % (speedChange.id, track.id), file=sys.stderr)
                continue
            # profileRef to infraAttributes with category speeds denotes a speed level
            # (without --train-category or for unknown profiles vMax is used)
            categorySpeeds = options.speedProfiles.get(speedChange.profileRef)
            if (options.trainCategory and speedChange.profileRef
                    and speedChange.profileRef not in options.warnedProfiles
                    and (categorySpeeds is None or getCategorySpeed(options, categorySpeeds) is None)):
                options.warnedProfiles.add(speedChange.profileRef)
                print("Warning: Cannot determine the speed of train category '%s' from profile '%s' "
                      "of speedChange '%s' on track '%s', using vMax." %
                      (options.trainCategory, speedChange.profileRef, speedChange.id, track.id), file=sys.stderr)
            if speedChange.dir == 'both':
                dirs = ['up', 'down']
            elif speedChange.dir == 'down':
                dirs = ['down']
            else:
                dirs = ['up']
            pos = float(speedChange.pos)
            for d in dirs:
                previous = validChanges[d].get(pos)
                if (previous is None or
                    (speedChange.vMax != "end" and
                     (previous[0].vMax == "end" or float(speedChange.vMax) < float(previous[0].vMax)))):
                    validChanges[d][pos] = (speedChange, categorySpeeds)

        for d, changes in validChanges.items():
            speeds = []
            startPos = beginPos if d == 'up' else endPos
            # a first speedChange behind the track start leaves the upstream speed valid before it
            startsWithoutSpeed = min(abs(pos - startPos) for pos in changes) > 0 if changes else False
            # process in driving direction
            for pos, (speedChange, categorySpeeds) in sorted(changes.items(), reverse=(d == 'down')):
                if categorySpeeds and getCategorySpeed(options, categorySpeeds) is not None:
                    speed = getCategorySpeed(options, categorySpeeds)
                elif speedChange.vMax == "end" or float(speedChange.vMax) >= 999:
                    # "end" and (before railML 2.3) 999.9 restore the speed valid before the restriction
                    if len(speeds) > 1:
                        speed = speeds[-2]
                    elif not speeds:
                        continue  # nothing to restore
                    elif startsWithoutSpeed:
                        # restore the speed of the upstream track (see resolveInheritedSpeeds)
                        speed = None
                    else:
                        print("Ignoring speedChange 'end' at pos %s for track %s because there is no previous speed" %
                              (speedChange.pos, track.id), file=sys.stderr)
                        continue
                else:
                    speed = float(speedChange.vMax)

                if speed is not None and speed <= 0:
                    print("Ignoring speedChange with speed %s at pos %s for track %s" %
                          (speed, speedChange.pos, track.id), file=sys.stderr)
                    continue
                if not options.noSpeeds:
                    if ((speeds and formatSpeed(speed) != formatSpeed(speeds[-1]))
                            or (not speeds and pos != (beginPos if d == 'up' else endPos))):
                        # only split if the speed changes in this direction
                        # (the speed at the start of the track is set on the edge itself)
                        splits.append((pos, speedChange.id, ""))
                    speedChanges[d].append((pos, speed))
                speeds.append(speed)

    # split at signals
    if track.ocsElements and track.ocsElements[0].signals:
        signals = sorted([(float(s.pos), s) for s in track.ocsElements[0].signals[0].signal
                          if isActive(s, options)])
        lastSplit = None
        for pos, signal in signals:
            # print(track.id, pos, signal.id)
            if signal.type in IMPORTED_SIGNALS:
                if isBufferStop(pos, track):
                    continue
                if not options.noSignals:
                    lastSplit = pos
                    splits.append((lastSplit, signal.id, "rail_signal"))
                    signalDir[signal.id] = signal.dir

            if signal.type is not None:
                coordAttrs = poiAttrs
                lateralAttr = ""
                coord = getCoordinate(signal, options.scale, useGeo, trackOffset, vis)
                if coord is None:
                    if lastSplit is not None:
                        coord = ("%s.%s_0" % (track.id, int(lastSplit - beginPos)), pos - lastSplit)
                    else:
                        coord = ("%s_0" % track.id, pos - beginPos)
                    coordAttrs = ('lane', 'pos')
                    if signal.dir in ("up", "down"):
                        lateralAttr = ' posLat="%s"' % (-0.7 if signal.dir == "up" else 0.7)
                else:
                    coord = offsetTrackEquipment(coord, pos * (options.scale if vis is not None else 1),
                                                 posCoords, signal.dir, useGeo)

                fpoi.write('    <poi id="%s" %s="%s" %s="%s"%s type="signal:%s" %s>\n' %
                           (signal.id, coordAttrs[0], coord[0], coordAttrs[1], coord[1], lateralAttr, signal.type,
                            markerStyle("signal:" + signal.type)))
                writeParam(fpoi, "description", signal.description)
                writeParam(fpoi, "name", signal.name)
                writeParam(fpoi, "dir", signal.dir or "unknown")
                fpoi.write('    </poi>\n')

    # split at road crossings
    crossingIds = set()
    crossingWidths = {}
    hadWarning = False
    if track.trackElements and track.trackElements[0].levelCrossings:
        for levelCrossing in track.trackElements[0].levelCrossings[0].levelCrossing:
            if not options.noCrossings:
                splits.append((float(levelCrossing.pos), levelCrossing.id, "rail_crossing"))
                # add roads or the rail_crossing will be removed as "invalid"
                coord = getCoordinate(levelCrossing, options.scale, useGeo, trackOffset, vis, posCoords)
                coord2 = getClosest(posCoords, coord, float(levelCrossing.pos) * options.scale)
                # railML gives the acute angle between the road and rail in degrees.
                try:
                    angle = float(levelCrossing.getAttributeSecure("angle", 90))
                except ValueError:
                    angle = 90
                if not 0 < angle <= 90:
                    angle = 90
                rotVec1 = rotLonLat(useGeo, coord, coord2, options.roadLength, 1, angle)
                rotVec2 = rotLonLat(useGeo, coord, coord2, options.roadLength, -1, angle)

                nodeA = "%s_sideA" % levelCrossing.id
                nodeB = "%s_sideB" % levelCrossing.id
                fnod.write('    <node id="%s" x="%.9g" y="%.9g"/>\n' % (nodeA, rotVec1[0], rotVec1[1]))
                fnod.write('    <node id="%s" x="%.9g" y="%.9g"/>\n' % (nodeB, rotVec2[0], rotVec2[1]))

                if levelCrossing.id in crossingIds:
                    if not hadWarning:
                        print("Not generating a POI for second instance of crossing %s for track %s." %
                              (levelCrossing.id, track.id), file=sys.stderr)
                        hadWarning = True
                    continue
                crossingIds.add(levelCrossing.id)
                try:
                    roadWidth = float(levelCrossing.getAttributeSecure("roadWidth", ""))
                    if math.isfinite(roadWidth) and roadWidth > 0:
                        crossingWidths[levelCrossing.id] = roadWidth / 2
                except ValueError:
                    pass

            # additional info as poi
            coord = getCoordinate(levelCrossing, options.scale, useGeo, trackOffset, vis, posCoords)
            fpoi.write('    <poi id="%s.%s" %s="%s" %s="%s" type="levelCrossing:%s" %s>\n' %
                       (levelCrossing.id, track.id, poiAttrs[0], coord[0], poiAttrs[1], coord[1],
                        levelCrossing.protection, markerStyle("levelCrossing")))
            writeParam(fpoi, "name", levelCrossing.name)
            writeParam(fpoi, "pos", levelCrossing.pos)
            writeParam(fpoi, "absPos", levelCrossing.absPos)
            fpoi.write('    </poi>\n')

    splits.sort()

    # merge duplicates
    prev = None
    mergedSplits = []
    for split in splits:
        if prev is None or prev[0] != split[0]:
            mergedSplits.append(list(split) + [[split[1]]])
        else:
            # merge attributes (keep the id of a switch or crossing to preserve connectivity)
            if mergedSplits[-1][1] in nodeSplits:
                newID = mergedSplits[-1][1]
            elif split[1] in nodeSplits:
                newID = split[1]
            else:
                newID = mergedSplits[-1][1] + "_" + split[1]
            mergedSplits[-1][1] = newID
            mergedSplits[-1][3].append(split[1])
            curType = mergedSplits[-1][2]
            if not curType:
                mergedSplits[-1][2] = split[2]
            elif split[2] and split[2] != curType:
                print("Ignoring secondary type 'type=\"%s\"' for split on edge '%s' at '%s'"
                      " with type 'type=\"%s\"'" %
                      (split[2], track.id, split[0], curType), file=sys.stderr)
        prev = split

    # ensure merged splits are found later
    splitNames = {}
    for split in mergedSplits:
        for componentID in split[3]:
            if componentID in signalDir:
                signalDir[split[1]] = signalDir[componentID]
                break
        name = next((elementNames[i] for i in [split[1]] + split[3] if i in elementNames), None)
        if name:
            splitNames[split[1]] = name

    splits = [(pos, sId, nodeType, ids) for pos, sId, nodeType, ids in mergedSplits]

    # add roads or the rail_crossing will be removed as "invalid" (after merge)
    for _, sId, _, ids in splits:
        origId = next((i for i in ids if i in crossingIds), None)
        if origId is not None:
            roadNodes = ("%s_sideA" % origId, "%s_sideB" % origId)
            if useGeo:
                crossingRoadNodes[sId] = roadNodes
            width = crossingWidths.get(origId)
            for side, node in zip(("A", "B"), roadNodes):
                edgeID = "%s_road%s" % (sId, side)
                crossingEdges.append(CrossingEdge((edgeID, sId, node, "passenger", "right", width)))
                crossingEdges.append(CrossingEdge(("-" + edgeID, node, sId, "passenger", "right", width)))

    return splits, splitNames


def getCrossingRoadElevations(netFile, crossingRoadNodes):
    elevations = {}
    for junction in parse_fast(netFile, "junction", ["id", "z"], optional=True):
        if junction.id in crossingRoadNodes and junction.z is not None:
            elevations.update(dict.fromkeys(crossingRoadNodes[junction.id], junction.z))
    return elevations


def setCrossingRoadElevations(nodeFile, elevations):
    # Retain the generated node file and reusable netconvert configuration.
    with TemporaryDirectory(dir=os.path.dirname(os.path.abspath(nodeFile))) as tmpDir:
        corrected = os.path.join(tmpDir, "crossing-roads.nod.xml")
        with sumolib.openz(nodeFile) as source, sumolib.openz(corrected, "w") as target:
            for line in source:
                node = re.match(r'(\s*<node id="([^"]+)"[^>]*)(/>\s*)$', line)
                if node is not None and node[2] in elevations:
                    line = '%s z=%s%s' % (node[1], quoteattr(elevations[node[2]]), node[3])
                target.write(line)
        os.replace(corrected, nodeFile)


def getTrackVis(element):
    for child in element.getChildList():
        if child.name == "trackVis":
            yield child
        else:
            yield from getTrackVis(child)


def parseTrackVis(options):
    nodePositions = dict()
    trackElementIDs = dict()
    visualizations = []
    selected = None
    for infile in options.infile:
        for visualization in parse(infile, 'infrastructureVisualization', ignoreXmlns=True):
            visualizations.append(visualization.id or "(no id)")
            if selected is None and (options.visualization is None or visualization.id == options.visualization):
                selected = visualization
    if options.visualization is not None and selected is None:
        print("Error: infrastructure visualization '%s' not found. Available IDs: %s." %
              (options.visualization, ", ".join(visualizations) or "(none)"), file=sys.stderr)
        sys.exit(1)
    if options.visualization is None and len(visualizations) > 1:
        print("Warning: multiple infrastructure visualizations available: %s; using '%s'." %
              (", ".join(visualizations), visualizations[0]), file=sys.stderr)
    tracks = (getTrackVis(selected) if selected is not None else
              (tr for infile in options.infile for tr in parse(infile, 'trackVis', ignoreXmlns=True)))
    for tr in tracks:
        te = []
        for tev in tr.trackElementVis or []:
            te.append(tev.ref)
            pos = tev.position[0]
            nodePositions[tev.ref] = (options.scale * float(pos.x), options.scale * float(pos.y))
        trackElementIDs[tr.ref] = te
    if not nodePositions:
        return None, None
    else:
        return nodePositions, trackElementIDs


def getAllElements(e):
    if e.hasAttribute("id") and (e.hasAttribute("pos") or e.hasAttribute("absPos")):
        yield e
    else:
        for c in e.getChildList():
            for e in getAllElements(c):
                yield e


def crossingKey(crossing):
    return tuple(sorted(i for c in crossing.connection for i in (c.id, c.ref)))


def parseElementNames(options):
    names = {}
    crossings = {}
    for infile in options.infile:
        for track in parseTracks(infile, options):
            for element in getAllElements(track):
                if element.attr_name:
                    names.setdefault(element.id, element.attr_name)
            connections = track.trackTopology[0].connections
            for crossing in (connections[0].crossing or []) if connections else []:
                nodeID = crossings.setdefault(crossingKey(crossing), crossing.id)
                if crossing.attr_name:
                    names.setdefault(nodeID, crossing.attr_name)
    return names


def getNodeDistance(n, n2, nodePositions):
    if n in nodePositions and n2 in nodePositions:
        return euclidean(nodePositions[n], nodePositions[n2])
    else:
        return 0


def getMileageChanges(topology):
    if not topology.mileageChanges:
        return {}
    beginPos = float(topology.trackBegin[0].pos)
    endPos = float(topology.trackEnd[0].pos)
    changes = topology.mileageChanges[0].mileageChange or []
    result = {}
    for change in changes:
        pos = float(change.pos)
        if beginPos < pos < endPos and change.absPos is not None and change.absPosIn is not None:
            result[pos] = change
    return result


def getMileageAnchors(trackBegin, trackEnd, changes):
    boundaries = [trackBegin] + [changes[pos] for pos in sorted(changes)] + [trackEnd]
    forward, backward = {}, {}
    signs = {}  # section start pos -> direction of the kilometrage (+1 raising, -1 falling)
    sign = 1
    for left, right in zip(boundaries, boundaries[1:]):
        leftPos, rightPos = float(left.pos), float(right.pos)
        leftMileage = float(left.absPos) if left.absPos is not None else None
        # The incoming mileage at a jump belongs to the section on its left.
        rightAbsPos = right.absPosIn if right.absPosIn is not None else right.absPos
        rightMileage = float(rightAbsPos) if rightAbsPos is not None else None
        if left.absDir == "raising":
            sign = 1
        elif left.absDir == "falling":
            sign = -1
        elif leftMileage is not None and rightMileage is not None and leftMileage != rightMileage:
            sign = 1 if rightMileage > leftMileage else -1
        if leftMileage is None:
            leftMileage = rightMileage - sign * (rightPos - leftPos)
        if rightMileage is None:
            rightMileage = leftMileage + sign * (rightPos - leftPos)
        signs[leftPos] = sign
        forward[leftPos] = sign * leftMileage
        # Reverse positions increase when travelling towards the track start.
        backward[-rightPos] = -sign * rightMileage
    return forward, backward, signs


def getSplitDistances(start, positions, anchors):
    anchorPos, anchor = start, anchors[start]
    distances = {start: anchor}
    for pos in positions:
        if pos in anchors:
            anchorPos, anchor = pos, anchors[pos]
        distances[pos] = anchor + (pos - anchorPos)
    return distances


def interpolateTrackPosition(pos, positions, coords):
    index = bisect_left(positions, pos)
    if index == len(positions):
        return coords[-1]
    if index == 0 or positions[index] == pos:
        return coords[index]
    fraction = (pos - positions[index - 1]) / (positions[index] - positions[index - 1])
    return tuple(start + fraction * (end - start) for start, end in zip(coords[index - 1], coords[index]))


@lru_cache(maxsize=None)
def getVerticalCRS(code):
    crs = pyproj.CRS.from_user_input(int(code) if code.isdigit() else code)
    if not crs.is_vertical or crs.is_compound:
        raise ValueError("expected a vertical coordinate system")
    axis = crs.axis_info[0]
    return crs.datum.name, axis.unit_conversion_factor * (-1 if axis.direction == "down" else 1)


def getGeoTrackShape(track, posCoords, geoMappings):
    heights = {}
    datums = set()
    for (pos, _), mapping in zip(posCoords, geoMappings):
        geoCoord = mapping.geoCoord[0]
        coord = geoCoord.coord.split()
        height = geoCoord.extraHeight
        if height is None and len(coord) >= 3:
            height = coord[2]
        if height is None:
            continue
        height = float(height)
        if not math.isfinite(height):
            continue
        if geoCoord.heightEpsgCode:
            try:
                datum, factor = getVerticalCRS(geoCoord.heightEpsgCode)
            except (ValueError, pyproj.exceptions.CRSError):
                print("Cannot read height at geoMapping '%s' in track '%s': invalid vertical CRS '%s'." %
                      (mapping.id, track.id, geoCoord.heightEpsgCode), file=sys.stderr)
                continue
            datums.add(datum)
            height *= factor
        heights[pos] = (height,)

    if len(datums) > 1:
        print("Ignoring heights in track '%s' with multiple vertical datums." % track.id, file=sys.stderr)
    elif heights:
        # Fill unsurveyed shape points along the track's linear reference.
        positions, values = zip(*sorted(heights.items()))
        return [coord + interpolateTrackPosition(pos, positions, values) for pos, coord in posCoords]
    return [coord for _, coord in posCoords]


def getTrackEquipment(track):
    if track.trackTopology and track.trackTopology[0].crossSections:
        for crossSection in track.trackTopology[0].crossSections[0].crossSection or []:
            yield "crossSection", crossSection
    if track.trackElements and track.trackElements[0].tunnels:
        for tunnel in track.trackElements[0].tunnels[0].tunnel or []:
            yield "tunnel", tunnel
    if track.ocsElements:
        ocs = track.ocsElements[0]
        for group, kind in (("trainDetectionElements", "trainDetector"),
                            ("trainDetectionElements", "trackCircuitBorder"),
                            ("balises", "balise"), ("derailers", "derailer"),
                            ("stopPosts", "stopPost")):
            collection = getattr(ocs, group)
            if collection:
                for element in getattr(collection[0], kind) or []:
                    yield kind, element


def writeTunnelEdges(fedg, track, startOffset, length, upPieces, downPieces, removedEdges):
    tunnels = []
    for kind, tunnel in getTrackEquipment(track):
        if kind != "tunnel" or not tunnel.id:
            continue
        try:
            pos = float(tunnel.pos)
            tunnelLength = float(tunnel.length or 0)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(pos) or not math.isfinite(tunnelLength) or tunnelLength <= 0:
            continue
        end = pos - tunnelLength if tunnel.dir == "down" else pos + tunnelLength
        start, end = sorted((pos - startOffset, end - startOffset))
        tunnels.append((start, end, tunnel.id))

    for pieces, reverse in ((upPieces, False), (downPieces, True)):
        for i, (start, edgeID) in enumerate(pieces):
            if edgeID in removedEdges:
                continue
            end = pieces[i + 1][0] if i + 1 < len(pieces) else length
            if reverse:
                start, end = length - end, length - start
            ids = [tunnelID for a, b, tunnelID in tunnels if a < end and b > start]
            if ids:
                fedg.write('    <edge id=%s>\n' % quoteattr(edgeID))
                writeParam(fedg, "tunnel", " ".join(ids))
                fedg.write('    </edge>\n')


def offsetTrackEquipment(coord, pos, posCoords, direction, useGeo):
    if direction not in ("up", "down"):
        return coord
    segment = None
    for (_, start), (endPos, end) in zip(posCoords, posCoords[1:]):
        if start != end:
            segment = start, end
            if pos < endPos:
                break
    if segment is None:
        return coord
    start, end = segment
    sign = 1 if direction == "up" else -1
    if useGeo:
        geod = pyproj.Geod(ellps="WGS84")
        azimuth = geod.inv(start[0], start[1], end[0], end[1])[0]
        return geod.fwd(coord[0], coord[1], azimuth + sign * 90, 0.7)[:2]
    length = euclidean(start, end)
    return (coord[0] + sign * 0.7 * (end[1] - start[1]) / length,
            coord[1] - sign * 0.7 * (end[0] - start[0]) / length)


def writeTrackEquipment(fpoi, track, posCoords, poiAttrs, useGeo, vis, posScale):
    elements = list(getTrackEquipment(track))
    if not elements or not posCoords:
        return
    positions, coords = zip(*posCoords)
    for kind, element in elements:
        if not element.id:
            continue
        try:
            pos = float(element.pos) * posScale
            length = float(element.length or 0) * posScale if kind == "tunnel" else 0
        except (TypeError, ValueError):
            continue
        if not math.isfinite(pos) or not math.isfinite(length):
            continue
        attrs = 'id=%s type="%s"' % (quoteattr(element.id), kind)
        name = ' name=%s' % quoteattr(element.attr_name) if element.attr_name is not None else ""
        if length > 0:
            exitPos = pos - length if element.dir == "down" else pos + length
            start, end = sorted((pos, exitPos))
            start, end = max(start, positions[0]), min(end, positions[-1])
            if start < end:
                first = interpolateTrackPosition(start, positions, coords)
                last = interpolateTrackPosition(end, positions, coords)
                section = (first,) + coords[bisect_right(positions, start):bisect_left(positions, end)] + (last,)
                if any(coord != first for coord in section):
                    shape = ' '.join(map(writeCoord, section))
                    fpoi.write('    <poly %s shape="%s" geo="%s" %s fill="false"%s'
                               % (attrs, shape, str(useGeo).lower(), markerStyle(kind, polygon=True), name))
                    params = [(key.rsplit("}", 1)[-1], value)
                              for key, (_, value) in zip(element._original_fields, element.getAttributes())
                              if key.rsplit("}", 1)[-1] == "crossSection"
                              or key.rsplit("}", 1)[-1].startswith("resistanceFactor")]
                    params += [("resistanceFactors", factors.toXML().strip())
                               for factors in element.resistanceFactors or []]
                    if params:
                        fpoi.write('>\n')
                        for key, value in params:
                            writeParam(fpoi, key, value)
                        fpoi.write('    </poly>\n')
                    else:
                        fpoi.write('/>\n')
                    continue

        coord = interpolateTrackPosition(pos, positions, coords)
        if useGeo and element.geoCoord:
            coord = getLonLat(element.geoCoord[0])
        elif vis is not None:
            coord = vis.get(element.id, coord)
        directional = kind in ("balise", "trackCircuitBorder", "derailer", "stopPost")
        if directional:
            coord = offsetTrackEquipment(coord, pos, posCoords, element.dir, useGeo)
        writeDirParam = directional and element.dir
        trainLength = getattr(element, "trainLength", None) if kind == "stopPost" else None
        writeTrainLength = trainLength is not None
        hasParams = writeDirParam or writeTrainLength
        fpoi.write('    <poi %s %s="%s" %s="%s" %s%s%s\n' %
                   (attrs, poiAttrs[0], coord[0], poiAttrs[1], coord[1], markerStyle(kind), name,
                    ">" if hasParams else "/>"))
        if writeDirParam:
            writeParam(fpoi, "dir", element.dir or "unknown")
        if writeTrainLength:
            writeParam(fpoi, "trainLength", trainLength)
        if hasParams:
            fpoi.write('    </poi>\n')


def writePlatforms(edges, fnod, track, posCoords, useGeo, posScale, options):
    if not track.trackElements or not track.trackElements[0].platformEdges or not posCoords:
        return
    positions, coords = zip(*posCoords)
    for platform in track.trackElements[0].platformEdges[0].platformEdge or []:
        if not platform.id or not isActive(platform, options):
            continue
        try:
            pos = float(platform.pos) * posScale
            length = float(platform.length) if platform.length is not None else options.stopLength
        except (TypeError, ValueError):
            continue
        if any((not math.isfinite(pos),
                not math.isfinite(length),
                length <= 0,
                not positions[0] <= pos <= positions[-1])):
            continue
        end = pos + (-length if platform.dir == "down" else length) * posScale
        start, end = max(min(pos, end), positions[0]), min(max(pos, end), positions[-1])
        if start >= end:
            start, end = max(pos - length * posScale, positions[0]), min(pos + length * posScale, positions[-1])
            if start >= end:
                continue
        section = ([interpolateTrackPosition(start, positions, coords)]
                   + list(coords[bisect_right(positions, start):bisect_left(positions, end)])
                   + [interpolateTrackPosition(end, positions, coords)])
        if useGeo:
            proj = pyproj.Proj(projparams="+proj=merc")
            section = [proj(*coord) for coord in section]
        section = move2side(section, -3 if platform.side == "left" else 3)
        if len(section) < 2 or section[0] == section[-1]:
            continue
        if useGeo:
            section = [proj(*coord, inverse=True) for coord in section]
        fromNode, toNode = platform.id + ".begin", platform.id + ".end"
        for nodeID, coord in ((fromNode, section[0]), (toNode, section[-1])):
            fnod.write('    <node id=%s x="%s" y="%s"/>\n' % (quoteattr(nodeID), coord[0], coord[1]))
        edge = PlatformEdge((platform.id, fromNode, toNode, "pedestrian", ' '.join(map(writeCoord, section)),
                             platform.attr_name, length if platform.length is not None else None), text="")
        for key in ("code", "dir", "description"):
            value = getattr(platform, key)
            if value is not None:
                edge.addChild("param", {"key": key, "value": value}, sortAttrs=False)
        edges.append(edge)


def formatSpeed(speed):
    return "%.2f" % (speed / 3.6) if speed is not None else None


def setSpeed(element, changes, pos, down, inherited, inheritMissing=False):
    """Set the speed in driving direction, or record an element that needs the upstream speed."""
    if down:
        passed = [(p, s) for p, s in changes if p >= pos]
        speed = min(passed)[1] if passed else None
    else:
        passed = [(p, s) for p, s in changes if p <= pos]
        speed = max(passed)[1] if passed else None
    if speed is not None:
        element.speed = formatSpeed(speed)
    elif passed or inheritMissing:
        inherited.append(element)


def recordTrackSpeed(edge, changes, pos, down, trackSpeeds, key, noSpeeds):
    # The final track definition supplies defaults for every occurrence of this ID.
    inherited = trackSpeeds[key][2] if key in trackSpeeds else []
    setSpeed(edge, changes, pos, down, inherited, not noSpeeds)
    trackSpeeds[key] = (edge.speed is not None, changes[-1][1] if changes else None, inherited)
    return inherited


def resolveInheritedSpeeds(trackSpeeds, con2End, conRefs, endTerminalCon, switchBranchOrientation):
    """Apply the upstream track's exit speed where the track has no speed at its start."""
    def predecessor(key):
        track, direction = key
        # driving up enters the track at its begin, driving down at its end
        entry = (track, "begin" if direction == "up" else "end")
        termCon = endTerminalCon.get(entry)
        if termCon is None or termCon not in conRefs:
            return None
        other = resolveEndpoint(conRefs[termCon], con2End, conRefs, endTerminalCon, switchBranchOrientation)
        if other is None:
            return None
        # the neighbour is left at its end if we enter at begin of an up-track and so on
        return (other[0], "up" if other[1] == "end" else "down")

    def entrySpeed(key, visited):
        info = trackSpeeds.get(key)
        if info is None or key in visited:
            return None
        visited.add(key)
        # speed at the end of the track
        hasStart, exitSpeed, _ = info
        if exitSpeed is not None:
            return exitSpeed
        pred = predecessor(key)
        return entrySpeed(pred, visited) if pred is not None and not hasStart else None

    for key, (hasStart, _, inherited) in trackSpeeds.items():
        if not hasStart and inherited:
            pred = predecessor(key)
            speed = entrySpeed(pred, {key}) if pred is not None else None
            if speed is not None:
                for element in inherited:
                    element.speed = formatSpeed(speed)


def addMacroHubs(options, groups, ocps, stopOCPs, usedNodes, allSplits, origTrack,
                 incomingEdges, outgoingEdges, edges, fcon, fstp, useGeo):
    """Connect macro terminals through directed rail edges without changing their track geometry."""
    if not groups:
        return set()
    usedEdgeIDs = set(origTrack)
    usedNodeIDs = set(usedNodes) | set(allSplits)
    hubNodes = set()
    usedCoords = {tuple(coord) for coord in usedNodes.values()}

    def nextID(used, base):
        result = base
        suffix = 2
        while result in used:
            result = "%s_%s" % (base, suffix)
            suffix += 1
        used.add(result)
        return result

    def addEdge(base, start, end, length):
        edge = nextID(usedEdgeIDs, base)
        edges.append(MacroEdge((edge, start, end, "railml.macro", 1000, length)))
        return edge

    def connect(source, target):
        fcon.write('    <connection from=%s to=%s fromLane="0" toLane="0"/>\n'
                   % (quoteattr(source), quoteattr(target)))

    for ocpRef, members in groups.items():
        inputs = [node for node, flow in members if flow != "out" and incomingEdges[node]]
        outputs = [node for node, flow in members if flow != "in" and outgoingEdges[node]]
        if not inputs and not outputs:
            continue

        prefix = "railml_macro_" + ocpRef
        entry = nextID(usedNodeIDs, prefix + "_entry")
        exit = nextID(usedNodeIDs, prefix + "_exit")
        points = [usedNodes[node] for node, _ in members]
        x = sum(coord[0] for coord in points) / len(points)
        y = sum(coord[1] for coord in points) / len(points)
        heights = [coord[2] for coord in points if len(coord) == 3]
        elevation = (sum(heights) / len(heights),) if heights else ()
        step = 0.00004 if useGeo else 4.
        for node, side in ((entry, -1), (exit, 1)):
            coord = (x + side * step, y, *elevation)
            while coord in usedCoords:
                coord = (coord[0] + side * step, y, *elevation)
            usedNodes[node] = coord
            usedCoords.add(coord)
            hubNodes.add(node)

        code, name, ocpType, parentOcp = ocps.get(ocpRef, (None, None, None, None))
        createStop = ocpRef not in stopOCPs and (ocpType in ('station', 'stoppingPoint')
                                                 or (options.waypoints and ocpType == 'blockPost'))
        length = max(0.01, options.stopLength) if createStop else 0.01
        through = addEdge(prefix, entry, exit, length)
        for node in inputs:
            spoke = addEdge(prefix + "_from_" + node, node, entry, 0.01)
            for edge in incomingEdges[node]:
                connect(edge, spoke)
            connect(spoke, through)
        for node in outputs:
            spoke = addEdge(prefix + "_to_" + node, exit, node, 0.01)
            connect(through, spoke)
            for edge in outgoingEdges[node]:
                connect(spoke, edge)

        if createStop:
            stop = ('    <trainStop id=%s lane=%s startPos="0" endPos="%s" name=%s friendlyPos="true"'
                    % (quoteattr(through + "@" + ocpRef), quoteattr(through + "_0"),
                       length, quoteattr(code or name or ocpRef)))
            if parentOcp:
                fstp.write(stop + '>\n')
                writeParam(fstp, 'parentOcpRef', parentOcp)
                fstp.write('    </trainStop>\n')
            else:
                fstp.write(stop + '/>\n')
    return hubNodes


def getStopPositions(options, track, direction, endPos):
    shift = options.stopLength
    if track.ocsElements and track.ocsElements[0].stopPosts and track.ocsElements[0].stopPosts[0].stopPost:
        cands = [(abs(float(p.pos) - endPos), p)
                 for p in track.ocsElements[0].stopPosts[0].stopPost if p.dir == direction]
        cands.sort()
        # avoid matching far-away stopPost if the current ocp does not define any
        if cands and cands[0][0] < 500:
            endPos = float(cands[0][1].pos)
            shift = 0
    if direction == "up":
        return endPos
    else:
        return track.length - endPos + shift


def writeLineTAZs(options, origTrack):
    lines = defaultdict(set)
    for infile in options.infile:
        for group in parse(infile, 'trackGroups', ignoreXmlns=True):
            for line in group.line or []:
                if line.id:
                    lines[line.id].update(ref.ref for ref in line.trackRef or [] if ref.ref)
    if not lines:
        return

    trackEdges = defaultdict(set)
    for edge in parse(options.net, 'edge'):
        track = origTrack.get(edge.id)
        if track is not None:
            trackEdges[track].add(edge.id)

    with sumolib.openz(options.lines_taz, 'w') as fout:
        sumolib.writeXMLHeader(fout, root="additional", options=options)
        for index, (line, tracks) in enumerate(sorted(lines.items())):
            edges = set().union(*(trackEdges[track] for track in tracks))
            if edges:
                color = ','.join(str(round(c * 255)) for c in colorsys.hsv_to_rgb(index / len(lines), 0.8, 1))
                fout.write('    <taz id=%s edges=%s color="%s"/>\n' %
                           (quoteattr(line), quoteattr(' '.join(sorted(edges))), color))
        fout.write("</additional>\n")


def writeOcpTAZs(options, ocps, ocpTracks, trackEdges):
    networkEdges = {edge.id for edge in parse(options.net, "edge")}
    ocpEdges = {
        ocpID: set().union(*(trackEdges[track] for track in refs)) & networkEdges
        for ocpID, refs in ocpTracks.items() if refs
    }
    ocpEdges = {ocpID: edges for ocpID, edges in ocpEdges.items() if edges}
    if not ocpEdges:
        return

    with sumolib.openz(options.ocp_taz, 'w') as fout:
        sumolib.writeXMLHeader(fout, root="tazs", schemaPath="taz_file.xsd", options=options)
        for index, ocpID in enumerate(sorted(ocpEdges)):
            color = ','.join(str(round(c * 255)) for c in colorsys.hsv_to_rgb(
                index / len(ocpEdges), 0.8, 1))
            name = ocps[ocpID][1]
            nameAttr = ' name=%s' % quoteattr(name) if name else ''
            fout.write('    <taz id=%s edges=%s color="%s"%s/>\n' %
                       (quoteattr(ocpID), quoteattr(' '.join(sorted(ocpEdges[ocpID]))), color, nameAttr))
        fout.write("</tazs>\n")


def main(options):

    useGeo = not options.noGeo and hasGeoData(options)
    macroLocations = defaultdict(list) if useGeo else None
    geographicOCPs = {} if useGeo else None
    ocps, ocpTracks = parseOCPs(options, geographicOCPs)
    options.speedProfiles, coordinateSystems = parseInfraAttributes(options)
    options.warnedProfiles = set()
    (con2Node, trackRelations, con2End, conRefs, endTerminalCon, switchBranchOrientation, midCons, blocked,
     crossingThrough, doubleCrossings, crossingCons) = parseConnections(options, macroLocations, coordinateSystems)
    elementNames = parseElementNames(options)

    if useGeo:
        for ocpRef, locations in macroLocations.items():
            geographicOCPs.setdefault(ocpRef, tuple(sum(axis) / len(axis) for axis in zip(*locations)))
    vis = None
    if useGeo:
        trackOffsets = defaultdict(lambda: (0, 0, 1))
        poiAttrs = ['lon', 'lat']
    else:
        trackOffsets = defaultdict(lambda: (0, 0, 1))
        nodePositions, trackElementIDs = parseTrackVis(options)
        vis = nodePositions
        if nodePositions is None:
            trackOffsets = computeTrackOffsets(options, trackRelations)
            nodePositions = computeNodePositions(options, trackOffsets)
        poiAttrs = ['x', 'y']

    edges = []
    with (sumolib.openz(options.nod, 'w') as fnod,
          sumolib.openz(options.con, 'w') as fcon,
          sumolib.openz(options.poi, 'w') as fpoi,
          sumolib.openz(options.stp_unsplit, 'w') as fstp):
        sumolib.writeXMLHeader(fnod, root="nodes", options=options)
        sumolib.writeXMLHeader(fcon, root="connections", options=options)
        sumolib.writeXMLHeader(fpoi, root="additional", options=options)
        sumolib.writeXMLHeader(fstp, root="additional", options=options)

        minLength = 1e400
        crossingIDs = {}  # (connectionIDs -> splitNodeID)
        splitIdOf = {}  # (track, switch / crossing id) -> split id
        splitEdges = {}  # (track, split id) -> {'up' | 'down': (edge before split, edge after split)}
        usedNodes = dict()  # id -> coord
        nodeNames = dict()
        nodeNamePriorities = dict()
        allSplits = dict()  # sId -> coord
        crossingRoadNodes = {}  # crossing split id -> two road stub node ids
        elevatedSplits = set()
        splitComponents = dict()  # sId -> merged ids
        trackSpeeds = dict()  # (track, direction) -> (explicit start speed, exit speed, elements inheriting speed)
        uncontrolledCons = []  # [(fromID, nodeID, toID), ...]
        removedEdges = set()  # edges that are closed by partial states
        jumps = []  # [(edgeID, fromNode, toNode), ...]
        incomingEdges = defaultdict(list)  # nodeID -> [edgeID, ...]
        outgoingEdges = defaultdict(list)  # nodeID -> [edgeID, ...]
        origTrack = dict()  # edgeID -> trackID
        macroTerminals = defaultdict(list)  # ocpRef -> [(node ID, flow direction)]
        stopOCPs = set()
        trackEdges = defaultdict(set)  # trackID -> split edge IDs
        trackEnds = dict()  # (trackID, "begin" | "end") -> (nodeID, edge arriving at the node, edge leaving the node)
        detectors = []
        tunnelEdges = StringIO()

        def setNodeName(nodeID, name, priority):
            if name and priority > nodeNamePriorities.get(nodeID, -1):
                nodeNames[nodeID] = name
                nodeNamePriorities[nodeID] = priority

        for infile in options.infile:
            defaultCRS = coordinateSystems.get(infile) if useGeo else None
            for track in parseTracks(infile, options):
                if defaultCRS:
                    applyTrackCRS(track, defaultCRS)
                if options.verbose:
                    print("Parsing track %s" % track.id)

                trackOffset = trackOffsets[track.id]
                topology = track.trackTopology[0]
                trackBegin = topology.trackBegin[0]
                trackEnd = topology.trackEnd[0]
                beginMacro = trackBegin.macroscopicNode[0] if trackBegin.macroscopicNode else None
                endMacro = trackEnd.macroscopicNode[0] if trackEnd.macroscopicNode else None
                beginFlow = beginMacro.flowDirection if beginMacro else None
                endFlow = endMacro.flowDirection if endMacro else None
                macroStation = (beginMacro.ocpRef if beginMacro and endMacro and beginMacro.ocpRef == endMacro.ocpRef
                                else None)

                mainDir = track.mainDir
                preferred, unknown, unpreferred = options.routingTypes
                if mainDir == 'both':
                    upRoutingType = downRoutingType = preferred
                elif mainDir in ('up', 'down'):
                    upRoutingType = preferred if mainDir == 'up' else unpreferred
                    downRoutingType = preferred if mainDir == 'down' else unpreferred
                else:
                    upRoutingType = downRoutingType = unknown
                if not options.mainDirOneway or options.bidi:
                    mainDir = 'none'
                elif mainDir == 'both':
                    mainDir = 'none'
                elif beginMacro or endMacro:
                    if mainDir == 'unknown':
                        mainDir = None
                    if mainDir is None:
                        up = beginFlow != 'in' and endFlow != 'out'
                        down = beginFlow != 'out' and endFlow != 'in'
                        if up != down:
                            mainDir = 'up' if up else 'down'
                if mainDir not in ('up', 'down', 'none'):
                    if mainDir is not None:
                        print("Warning: Unknown mainDir '%s' for track '%s', using '%s'." % (
                            mainDir, track.id, options.dirUnknown), file=sys.stderr)
                    mainDir = options.dirUnknown
                writeUp = mainDir == 'up' or mainDir == 'none'
                writeDown = mainDir == 'down' or mainDir == 'none'

                mileageChanges = getMileageChanges(topology)
                if mileageChanges:
                    forwardAnchors, backwardAnchors, mileageSigns = getMileageAnchors(
                        trackBegin, trackEnd, mileageChanges)

                kilometrage = None
                startOffset = float(trackBegin.pos)
                endOffset = float(trackEnd.pos)
                length = endOffset - startOffset
                kilometrageSign = 1
                if not useGeo and vis is None:
                    for elem in [trackBegin, trackEnd]:
                        # Populate missing endpoint mileage from the abstract layout.
                        getCoordinate(elem, options.scale, useGeo, trackOffset)
                if trackBegin.absPos is not None:
                    startMileage = float(trackBegin.absPos)
                    kilometrageLength = (float(trackEnd.absPos) - startMileage
                                         if trackEnd.absPos is not None else None)
                    if trackBegin.absDir == 'falling' or (trackBegin.absDir != 'raising'
                                                          and kilometrageLength is not None and kilometrageLength < 0):
                        kilometrageSign = -1
                    if kilometrageLength is not None or trackBegin.absDir in ('raising', 'falling'):
                        kilometrage = kilometrageSign * startMileage
                    if kilometrageLength is not None and abs(length - kilometrageSign * kilometrageLength) > 0.5:
                        if not mileageChanges:
                            # jumps declared as mileageChange are handled and need no warning
                            print("Kilometrage jump for track %s (length=%s, kilometrageLength=%s)" %
                                  (track.id, length, kilometrageLength), file=sys.stderr)
                        # avoid shape errors due to jump
                        if not useGeo and vis is None:
                            trackEnd.absPos = startMileage + kilometrageSign * length
                            nodePositions[trackEnd.id] = getCoordinate(
                                trackEnd, options.scale, False, trackOffsets[track.id])

                shape = []  # edge shape
                posCoords = []  # reference point for computing orthogonal shapes (roads & rivers)
                if useGeo:
                    geoMappings = [mapping for mapping in getGeoMappings(track) if mapping.geoCoord]
                    for geoMapping in geoMappings:
                        lonLat = getCoordinate(geoMapping, options.scale, useGeo, trackOffset)
                        posCoords.append((float(geoMapping.pos), lonLat))
                    shape = getGeoTrackShape(track, posCoords, geoMappings)
                    if not shape and (beginMacro or endMacro):
                        for terminal, macro in ((trackBegin, beginMacro), (trackEnd, endMacro)):
                            lonLat = getCoordinate(terminal, options.scale, True, trackOffset)
                            if lonLat is None and macro:
                                lonLat = geographicOCPs.get(macro.ocpRef)
                            if lonLat is not None:
                                posCoords.append((float(terminal.pos), lonLat))
                        if len(posCoords) > 1:
                            shape = [coord for _, coord in posCoords]
                    posCoords.sort()
                elif vis is not None:
                    for te in getAllElements(track):
                        if te.id in nodePositions:
                            pos = te.abspos if te.abspos is not None else te.pos
                            posCoords.append((float(pos) * options.scale, nodePositions[te.id]))
                    posCoords.sort()
                    if len(posCoords) > 1:
                        # elements at the same pos may be drawn at different coordinates:
                        # order them along the track direction to avoid folding the shape back
                        start, end = posCoords[0][1], posCoords[-1][1]
                        direction = (end[0] - start[0], end[1] - start[1])
                        posCoords.sort(key=lambda pc: (pc[0], (pc[1][0] - start[0]) * direction[0]
                                                       + (pc[1][1] - start[1]) * direction[1]))
                    for p, coord in posCoords:
                        if not shape or shape[-1] != coord:
                            shape.append(coord)
                else:
                    for elem in [trackBegin, trackEnd]:
                        xy = getCoordinate(elem, options.scale, useGeo, trackOffset)
                        shape.append(xy)
                        posCoords.append((float(elem.pos), xy))
                syntheticLength = length == 0 and (beginMacro or endMacro)
                if syntheticLength and shape:
                    length = max(0.01, options.stopLength) if macroStation else 0.01
                    if shape[-1] == shape[0]:
                        coord = shape[0]
                        shape = [coord, (coord[0] + (0.00001 if useGeo else 1.), *coord[1:])]
                        if not useGeo and vis is None:
                            nodePositions[trackEnd.id] = shape[-1]
                track.length = length
                minLength = min(length, minLength)
                if not shape or (len(shape) == 1 and shape[0][:2] == (0, 0)):
                    print("Ignoring track %s with invalid shape in file %s." %
                          (track.id, infile), file=sys.stderr)
                    continue

                fromNode = trackBegin.id
                toNode = trackEnd.id

                # join nodes at sequential tracks by substituting node ids (unless they are far apart)
                for terminal in [trackBegin, trackEnd]:
                    c = getTerminalConnection(track, terminal, con2Node)
                    if c is not None:
                        if terminal == trackEnd:
                            toNode2 = con2Node[c.id]
                            if vis and getNodeDistance(toNode, toNode2, nodePositions) > 1:
                                if writeUp:
                                    jump = ('jump_%s_end' % track.id, toNode, toNode2)
                                    jumps.append(jump)
                                    edges.append(JumpEdge(jump + (str(track.type), "0.01", "0.01", 1000)))
                                if writeDown:
                                    jump = ('-jump_%s_end' % track.id, toNode2, toNode)
                                    jumps.append(jump)
                                    edges.append(JumpEdge(jump + (str(track.type), "0.01", "0.01", 1000)))
                            else:
                                toNode = toNode2
                        else:
                            fromNode2 = con2Node[c.id]
                            if vis and getNodeDistance(fromNode, fromNode2, nodePositions) > 1:
                                if writeUp:
                                    jump = ('jump_%s_start' % track.id, fromNode2, fromNode)
                                    jumps.append(jump)
                                    edges.append(JumpEdge(jump + (str(track.type), "0.01", "0.01", 1000)))
                                if writeDown:
                                    jump = ('-jump_%s_start' % track.id, fromNode, fromNode2)
                                    jumps.append(jump)
                                    edges.append(JumpEdge(jump + (str(track.type), "0.01", "0.01", 1000)))
                            else:
                                fromNode = fromNode2

                if fromNode not in usedNodes or fromNode == trackBegin.id:
                    usedNodes[fromNode] = shape[0]
                if toNode not in usedNodes or toNode == trackEnd.id:
                    usedNodes[toNode] = shape[-1]
                for macro, node in ((beginMacro, fromNode), (endMacro, toNode)):
                    if macro and macro.ocpRef:
                        macroTerminals[macro.ocpRef].append((node, macro.flowDirection))

                for terminal, nodeID in ((trackBegin, fromNode), (trackEnd, toNode)):
                    setNodeName(nodeID, elementNames.get(terminal.id), 0)
                    connections = track.trackTopology[0].connections
                    for elements in ([connections[0].switch, connections[0].crossing] if connections else []):
                        for element in elements or []:
                            if float(element.pos) == float(terminal.pos):
                                setNodeName(nodeID, elementNames.get(element.id), 2)

                closures = getClosures(track, options)
                crossingEdges = []
                signalDir = dict()  # id -> dir
                speedChanges = defaultdict(list)  # dir -> [(pos, speed), ...]
                try:
                    splits, splitNames = findSplits(options, track, posCoords, crossingEdges, fpoi, fnod,
                                                    useGeo, trackOffset, poiAttrs, crossingIDs, vis, signalDir,
                                                    speedChanges, splitIdOf, elementNames, crossingRoadNodes)
                    if useGeo and splits and any(len(coord) == 3 and coord[2] != 0 for coord in shape):
                        elevatedSplits.update(sId for _, sId, _, _ in splits)
                    if mileageChanges:
                        splitIDs = {pos: ids for pos, _, _, ids in splits}
                        for pos, change in mileageChanges.items():
                            if pos in splitIDs:
                                splitIDs[pos].append(change.id)
                            else:
                                splits.append((pos, change.id, "", [change.id]))
                        splits.sort(key=lambda split: split[0])
                    for pos, sId, _, ids in splits:
                        coord = shape[0] if pos == 0 else None
                        allSplits[sId] = coord
                        splitComponents[sId] = ids
                        if pos in (float(trackBegin.pos), float(trackEnd.pos)):
                            nodeID = fromNode if pos == float(trackBegin.pos) else toNode
                            for componentID in ids:
                                if componentID in elementNames:
                                    setNodeName(nodeID, elementNames[componentID], 1)
                                    break
                except TypeError as e:
                    print("Error on parsing splits for track %s in file %s (%s)" %
                          (track.id, infile, e), file=sys.stderr)
                    raise

                if not useGeo and vis is None:
                    # derive internal shape points to "bend" side tracks
                    fromPos = shape[0]
                    x, y = fromPos
                    shape = [(x + kilometrageSign * (pos * options.scale - startOffset), y) for pos, _, _, _ in splits]
                    shape = [nodePositions[fromNode]] + shape + [nodePositions[toNode]]

                name = track.code or track.attr_name or None

                forwardMileage, backwardMileage = {}, {}
                if mileageChanges:
                    positions = [pos for pos, _, _, _ in splits if startOffset < pos < endOffset]
                    # A zero anchor does not advance in netconvert, so supply each split's mileage explicitly.
                    forwardMileage = getSplitDistances(startOffset, positions, forwardAnchors)
                    backwardMileage = getSplitDistances(-endOffset,
                                                        (-pos for pos in reversed(positions)), backwardAnchors)

                if writeUp:
                    edge = TrackEdge((track.id, fromNode, toNode, ' '.join(writeCoord(p) for p in shape),
                                      str(track.type), upRoutingType, name,
                                      forwardMileage.get(startOffset, kilometrage),
                                      length or None, None),
                                     text="")
                    inherited = recordTrackSpeed(edge, speedChanges['up'], startOffset, False,
                                                 trackSpeeds, (track.id, 'up'), options.noSpeeds)
                    children = []

                    idBefore = track.id
                    pieceStart = 0
                    upPieces = [(0, track.id)]
                    for splitPos, sId, nodeType, _ in splits:
                        pos = splitPos - startOffset  # position on the edge
                        # default id after split assigned by netconvert
                        idAfter = "%s.%i" % (track.id, pos)
                        idAfterAttr = None
                        if idAfter == idBefore:
                            idAfter = "%s%.3f" % (track.id, pos)
                            idAfterAttr = idAfter
                        origTrack[idAfter] = track.id
                        if 1 <= pos <= length - 1:
                            splitEdges.setdefault((track.id, sId), {})['up'] = (idBefore, idAfter)
                        split = TrackSplit((sId, pos, idAfterAttr, nodeType or None, None,
                                            forwardMileage.get(splitPos), splitNames.get(sId)))
                        setSpeed(split, speedChanges['up'], splitPos, False, inherited)
                        children.append(split)
                        if signalDir.get(sId) == "down":
                            if pos < 1:
                                # No split. figure out upstream edges(s) later
                                uncontrolledCons.append((None, fromNode, track.id))
                            elif pos > length - 1:
                                # No split. figure out downstream edges(s) later
                                uncontrolledCons.append((idBefore, toNode, None))
                            else:
                                uncontrolledCons.append((idBefore, sId, idAfter))
                        if pos >= 1 and pos <= length - 1:
                            upPieces.append((pos, idAfter))
                            if isClosed(closures, startOffset, pieceStart, pos):
                                removedEdges.add(idBefore)
                            pieceStart = pos
                            idBefore = idAfter

                    if isClosed(closures, startOffset, pieceStart, length):
                        removedEdges.add(idBefore)
                    edge.setChildList(children)
                    edges.append(edge)
                    incomingEdges[toNode].append(idBefore)
                    trackEnds[(track.id, "end")] = (toNode, idBefore, None)
                    trackEnds[(track.id, "begin")] = (fromNode, None, track.id)
                    outgoingEdges[fromNode].append(track.id)
                    origTrack[idBefore] = track.id
                    origTrack[track.id] = track.id

                if writeDown:
                    nID = "-" + track.id
                    distance = -kilometrage - length if kilometrage is not None else None
                    edge = TrackEdge((nID, toNode, fromNode, ' '.join(writeCoord(p) for p in reversed(shape)),
                                      str(track.type), downRoutingType, name, backwardMileage.get(-endOffset, distance),
                                      length or None, None),
                                     text="")
                    inherited = recordTrackSpeed(edge, speedChanges['down'], startOffset + length, True,
                                                 trackSpeeds, (track.id, 'down'), options.noSpeeds)
                    children = []

                    idBefore = "-" + track.id
                    pieceStart = 0
                    downPieces = [(0, nID)]
                    for splitPos, sId, nodeType, _ in reversed(splits):
                        nPos = length - (splitPos - startOffset)
                        # default id after split assigned by netconvert
                        idAfter = "%s.%i" % (nID, nPos)
                        idAfterAttr = None
                        if idAfter == idBefore:
                            idAfter = "%s%.3f" % (nID, nPos)
                            idAfterAttr = idAfter
                        origTrack[idAfter] = track.id
                        if 1 <= nPos <= length - 1:
                            splitEdges.setdefault((track.id, sId), {})['down'] = (idBefore, idAfter)
                        split = TrackSplit((sId, nPos, idAfterAttr, nodeType or None, None,
                                            backwardMileage.get(-splitPos), splitNames.get(sId)))
                        setSpeed(split, speedChanges['down'], splitPos, True, inherited)
                        children.append(split)
                        if signalDir.get(sId) == "up":
                            if nPos < 1:
                                # No split. figure out upstream edges(s) later
                                uncontrolledCons.append((None, toNode, nID))
                            elif nPos > length - 1:
                                # No split. figure out downstream edges(s) later
                                uncontrolledCons.append((idBefore, fromNode, None))
                            else:
                                uncontrolledCons.append((idBefore, sId, idAfter))
                        if nPos >= 1 and nPos <= length - 1:
                            downPieces.append((nPos, idAfter))
                            if isClosed(closures, startOffset, length - nPos, length - pieceStart):
                                removedEdges.add(idBefore)
                            pieceStart = nPos
                            idBefore = idAfter

                    if isClosed(closures, startOffset, 0, length - pieceStart):
                        removedEdges.add(idBefore)
                    edge.setChildList(children)
                    edges.append(edge)
                    incomingEdges[fromNode].append(idBefore)
                    _, inEnd, outEnd = trackEnds.get((track.id, "end"), (toNode, None, None))
                    trackEnds[(track.id, "end")] = (toNode, inEnd, nID)
                    _, inBegin, outBegin = trackEnds.get((track.id, "begin"), (fromNode, None, None))
                    trackEnds[(track.id, "begin")] = (fromNode, idBefore, outBegin)
                    outgoingEdges[toNode].append(nID)
                    origTrack[idBefore] = track.id
                    origTrack[nID] = track.id

                writeTunnelEdges(tunnelEdges, track, startOffset, length,
                                 upPieces if writeUp else [], downPieces if writeDown else [], removedEdges)
                for pieces in (upPieces if writeUp else [], downPieces if writeDown else []):
                    trackEdges[track.id].update(edgeID for _, edgeID in pieces if edgeID not in removedEdges)

                edges.extend(crossingEdges)
                writeTrackEquipment(fpoi, track, posCoords, poiAttrs, useGeo, vis,
                                    options.scale if vis is not None else 1)
                platformCoords = posCoords
                if vis is not None:
                    platformCoords = sorted((float(te.pos) * options.scale, nodePositions[te.id])
                                            for te in getAllElements(track)
                                            if te.id in nodePositions and te.pos is not None)
                    if len(platformCoords) > 1:
                        start, end = platformCoords[0][1], platformCoords[-1][1]
                        direction = (end[0] - start[0], end[1] - start[1])
                        platformCoords.sort(key=lambda pc: (pc[0], (pc[1][0] - start[0]) * direction[0]
                                                            + (pc[1][1] - start[1]) * direction[1]))
                writePlatforms(edges, fnod, track, platformCoords, useGeo,
                               options.scale if vis is not None else 1, options)

                if options.detectors:
                    for kind, element in getTrackEquipment(track):
                        if kind != "trainDetector" or not element.id:
                            continue
                        try:
                            pos = float(element.pos) - startOffset
                        except (TypeError, ValueError):
                            continue
                        if (not math.isfinite(pos) or not 0 <= pos <= length
                                or isClosed(closures, startOffset, pos, pos)):
                            continue
                        for enabled, pieces, detID, detPos in (
                                (writeUp, upPieces if writeUp else [], element.id, pos),
                                (writeDown, downPieces if writeDown else [], "-" + element.id, length - pos)):
                            if enabled:
                                index = bisect_right([p for p, _ in pieces], detPos) - 1
                                piecePos, edgeID = pieces[index]
                                if edgeID not in removedEdges:
                                    detectors.append((detID, edgeID + "_0", detPos - piecePos))

                splits = [pos for pos, _, _, _ in splits]
                # write trainStops
                if track.trackTopology[0].crossSections and track.trackTopology[0].crossSections[0].crossSection:
                    if splits and splits[0] != 0:
                        splits = [0] + splits
                    for crossSection in track.trackTopology[0].crossSections[0].crossSection:
                        if crossSection.ocpRef in ocps:
                            ocpCode, ocpName, ocpType, parentOcp = ocps[crossSection.ocpRef]
                            if ocpType in STOP_OCPS or options.waypoints:
                                endPos = float(crossSection.pos) - startOffset
                                if isClosed(closures, startOffset, endPos, endPos):
                                    continue
                                stationName = ocpCode
                                if not stationName:
                                    stationName = ocpName
                                if not stationName:
                                    stationName = crossSection.attr_name
                                # params for matching ocpTT/@ocpRef and ocpTT/@trackInfo in railml_importTimetable.py
                                params = []
                                if ocpName and ocpName != stationName:
                                    params.append(('ocpName', ocpName))
                                if parentOcp:
                                    params.append(('parentOcpRef', parentOcp))
                                if options.allParams:
                                    params.append(('ocp', crossSection.ocpRef))
                                    params.append(('ocpType', ocpType))
                                    if track.code:
                                        params.append(('trackCode', track.code))
                                    if track.attr_name:
                                        params.append(('trackName', track.attr_name))
                                    if kilometrage is not None and crossSection.absPos is not None:
                                        params.append(('km', crossSection.absPos))

                                trainStops = []
                                stopSign = kilometrageSign
                                if mileageChanges:
                                    # the kilometrage direction may change at a mileageChange
                                    stopSign = mileageSigns[max(p for p in mileageSigns if p <= endPos + startOffset)]
                                stopID = "%s@%s" % (track.id, crossSection.ocpRef)
                                if writeUp:
                                    stopPos = length if syntheticLength else getStopPositions(
                                        options, track, "up", endPos)
                                    trainStops.append((stopID, track.id, stopPos, stopSign))
                                if writeDown:
                                    stopPos = length if syntheticLength else getStopPositions(
                                        options, track, "down", endPos)
                                    trainStops.append(("-" + stopID, "-" + track.id, stopPos,
                                                       -stopSign))
                                if macroStation == crossSection.ocpRef and (
                                        (writeUp and beginFlow != 'in' and endFlow != 'out')
                                        or (writeDown and endFlow != 'in' and beginFlow != 'out')):
                                    stopOCPs.add(macroStation)
                                # block posts get a different color than regular stops
                                stopColor = ' color="orange"' if ocpType not in STOP_OCPS else ''
                                for stopID, edge, endPos, kmSign in trainStops:
                                    # kmDir: whether kilometrage increases or decreases when driving along the stop edge
                                    # make a copy because these parametesr are added per direction
                                    kmParams = list(params)
                                    if options.allParams and kilometrage is not None:
                                        kmParams.append(('kmDir', 'up' if kmSign > 0 else 'down'))
                                    paramsClose = ('>\n'
                                                   + ''.join([8 * ' ' + '<param key=%s value=%s/>\n' %
                                                             (quoteattr(k), quoteattr(str(v))) for k, v in kmParams])
                                                   + 4 * ' ' + '</trainStop')
                                    startPos = max(0, endPos - options.stopLength)
                                    endPos = min(endPos, length)
                                    fstp.write('    <trainStop id="%s" lane="%s_0" startPos="%.2f" endPos="%.2f"'
                                               ' name=%s friendlyPos="true"%s%s>\n'
                                               % (stopID, edge, startPos, endPos,
                                                  quoteattr(stationName), stopColor, paramsClose))

                # write briges and rivers (pois)
                if track.trackElements and track.trackElements[0].bridges:
                    # misspelled bridge as brigde in railm2 standard (!)
                    for bridge in track.trackElements[0].bridges[0].brigde:
                        # indicate the river by an orthogonal shape
                        coord = getCoordinate(bridge, options.scale, useGeo, trackOffset, vis, posCoords)
                        coord2 = getClosest(posCoords, coord, float(bridge.pos) * options.scale)
                        rotVec1 = rotLonLat(useGeo, coord, coord2, 100, 1)
                        rotVec2 = rotLonLat(useGeo, coord, coord2, 100, -1)
                        shape = ' '.join(['%f,%f' % p for p in [rotVec1, rotVec2]])
                        cType = "unknown"
                        cName = None
                        if bridge.crossedElements:
                            cType = bridge.crossedElements[0].crossedElement[0].type
                            cName = bridge.crossedElements[0].crossedElement[0].attr_name

                        fpoi.write('    <poly id="%s" shape="%s" geo="%s" type="%s" %s>\n' % (
                                   bridge.id, shape, useGeo, cType, markerStyle("crossed:" + str(cType), polygon=True)))
                        if cName is not None:
                            writeParam(fpoi, "name", cName)
                        fpoi.write('    </poly>\n')

                        fpoi.write('    <poi id="%s" %s="%s" %s="%s" type="bridge" %s>\n' % (
                                   bridge.id, poiAttrs[0], coord[0], poiAttrs[1], coord[1], markerStyle("bridge")))
                        writeParam(fpoi, "name", bridge.attr_name)
                        writeParam(fpoi, "pos", bridge.pos)
                        writeParam(fpoi, "absPos", bridge.absPos)
                        fpoi.write('    </poi>\n')

        # write nodes with updated coordinates
        if vis:
            # override split positions
            for nodeID in allSplits:
                if nodeID in vis:
                    usedNodes[nodeID] = vis[nodeID]
                else:
                    for componentID in splitComponents[nodeID]:
                        if componentID in vis:
                            usedNodes[nodeID] = vis[componentID]
                            break
        hubNodes = addMacroHubs(options, macroTerminals, ocps, stopOCPs, usedNodes, allSplits, origTrack,
                                incomingEdges, outgoingEdges, edges, fcon, fstp, useGeo)
        jumpNodes = set()
        for edgeID, fromNode, toNode in jumps:
            jumpNodes.add(fromNode)
            jumpNodes.add(toNode)

        for nodeID, coord in usedNodes.items():
            if vis is None:
                coord = allSplits.get(nodeID, coord)
                if coord is None:
                    continue
            shape = ' z="%.9g"' % coord[2] if len(coord) == 3 else ''
            if nodeID in jumpNodes:
                # avoid strange junction shapes when attaching to jump edges at arbitrary angle
                shape = ' shape="%s %s"' % (writeCoord(coord), writeCoord(coord))
            if nodeID in hubNodes:
                shape += ' type="unregulated"'
            name = ' name=%s' % quoteattr(nodeNames[nodeID]) if nodeID in nodeNames else ''
            fnod.write('    <node id="%s" x="%.9g" y="%.9g"%s%s/>\n' % (nodeID, coord[0], coord[1], shape, name))

        writeExplicitConnections(options, trackEnds, con2End, conRefs, endTerminalCon, switchBranchOrientation,
                                 midCons, splitIdOf, splitEdges, blocked, crossingThrough,
                                 doubleCrossings, crossingCons)

        for fromID, nodeID, toID in uncontrolledCons:
            if fromID is None:
                fromIDs = incomingEdges[nodeID]
            else:
                fromIDs = [fromID]
            if toID is None:
                toIDs = outgoingEdges[nodeID]
            else:
                toIDs = [toID]
            if len(fromIDs) * len(toIDs) == 0:
                print("Could not declare uncontrolled connections at rail_signal node '%s'" % nodeID, file=sys.stderr)
            # print(nodeID, fromIDs, toIDs)
            for fID in fromIDs:
                for tID in toIDs:
                    fcon.write('    <connection from="%s" fromLane="0" to="%s" toLane="0" uncontrolled="true"/>\n' % (
                        fID, tID))

        # ensure jump edges have connections regardless of angle
        for edgeID, fromNode, toNode in jumps:
            for inID in incomingEdges[fromNode]:
                fcon.write('    <connection from="%s" to="%s" fromLane="0" toLane="0"/>\n' % (inID, edgeID))
            for outID in outgoingEdges[toNode]:
                fcon.write('    <connection from="%s" to="%s" fromLane="0" toLane="0"/>\n' % (edgeID, outID))

        fnod.write("</nodes>\n")
        fcon.write("</connections>\n")
        fpoi.write("</additional>\n")
        fstp.write("</additional>\n")

    resolveInheritedSpeeds(trackSpeeds, con2End, conRefs, endTerminalCon, switchBranchOrientation)
    with sumolib.openz(options.edg, 'w') as fedg:
        sumolib.writeXMLHeader(fedg, root="edges", options=options)
        for edge in edges:
            fedg.write(edge.toXML("    "))
        fedg.write("</edges>\n")

    # build network
    netTmp = options.basename + ".tmp.net.xml"
    args = [NETCONVERT,
            "-n", options.nod,
            "-e", options.edg,
            "-x", options.explicitCon,
            "--ptstop-files", options.stp_unsplit,
            "--ptstop-output.no-bidi",
            "--default.allow", "rail",
            "--default.spreadtype", "center",
            "--railway.access-distance", "1",
            "--plain.extend-edge-shape",  # helps if geoMapping does not extend to the terminal node / switch
            # "--no-internal-links",
            "--ignore-errors.edge-type"]

    if options.stopReversals:
        args += ["--railway.topology.repair.stop-turn"]

    if options.bidi:
        args += ["--railway.topology.all-bidi"]
        if hubNodes:
            # Explicit macro flows still apply when the original tracks are bidirectional.
            trackIDs = options.basename + ".bidi.txt"
            with sumolib.openz(trackIDs, 'w') as f:
                f.write("\n".join(origTrack) + "\n")
            args += ["--railway.topology.all-bidi.input-file", trackIDs]

    if useGeo:
        args += ["--proj.utm"]
    else:
        args += ["--offset.disable-normalization"]
        # abstract network (no real coordinates): do not limit speed on turning connections
        args += ["--junctions.limit-turn-speed", "-1"]

    if not elevatedSplits.isdisjoint(crossingRoadNodes):
        # A crossing can share a split with another track that supplies its elevation.
        withoutRoads = [prefix + crossing + "_road" + side
                        for crossing in crossingRoadNodes for side in ("A", "B") for prefix in ("", "-")]
        with TemporaryDirectory() as tmpDir:
            railNet = os.path.join(tmpDir, "rail.net.xml")
            sizingArgs = args + ["-o", railNet, "--ptstop-output", os.path.join(tmpDir, "stops.add.xml"),
                                 "--remove-edges.explicit", ",".join(withoutRoads), "--no-warnings"]
            if subprocess.call(sizingArgs, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
                elevations = getCrossingRoadElevations(railNet, crossingRoadNodes)
                if elevations:
                    setCrossingRoadElevations(options.nod, elevations)

    args += ["-o", netTmp, "--ptstop-output", options.stp]
    subprocess.call(args + ["-C", options.basename + ".netccfg"])
    buildStatus = subprocess.call(args)

    # call netconvert again: setting uncontrolled connections interferes with connection guessing otherwise
    args2 = [NETCONVERT, "-s", netTmp, "-o", options.net, "-x", options.con, "--no-warnings"]
    if tunnelEdges.getvalue():
        tunnelFile = options.basename + ".tunnel.edg.xml"
        with sumolib.openz(tunnelFile, 'w') as f:
            sumolib.writeXMLHeader(f, root="edges", rootAttrs=None, options=options)
            f.write(tunnelEdges.getvalue())
            f.write("</edges>\n")
        args2 += ["-e", tunnelFile]
    if removedEdges:
        # edges created by splits can only be removed after loading the network
        args2 += ["--remove-edges.explicit", ",".join(sorted(removedEdges))]
    if not useGeo:
        args2 += ["--junctions.limit-turn-speed", "-1"]
    roadElevations = {}
    if buildStatus == 0 and crossingRoadNodes:
        # Use the actual height of each split junction after netconvert places it on the rail shape.
        roadElevations = getCrossingRoadElevations(netTmp, crossingRoadNodes)
    if roadElevations:
        with TemporaryDirectory() as tmpDir:
            nodePatch = os.path.join(tmpDir, "crossing-roads.nod.xml")
            with sumolib.openz(nodePatch, 'w') as patchFile:
                sumolib.writeXMLHeader(patchFile, root="nodes")
                for nodeID, z in roadElevations.items():
                    patchFile.write('    <node id=%s z="%s"/>\n' % (quoteattr(nodeID), z))
                patchFile.write("</nodes>\n")
            subprocess.call(args2 + ["-n", nodePatch])
    else:
        subprocess.call(args2)
    writeOcpTAZs(options, ocps, ocpTracks, trackEdges)

    writeLineTAZs(options, origTrack)

    if options.detectors:
        with sumolib.openz(options.det, 'w') as fdet:
            sumolib.writeXMLHeader(fdet, root="additional", options=options)
            for detID, lane, pos in detectors:
                fdet.write('    <instantInductionLoop id=%s lane=%s pos="%s" file=%s friendlyPos="true"/>\n' %
                           (quoteattr(detID), quoteattr(lane), pos,
                            quoteattr(os.path.basename(options.basename) + ".detector-output.xml")))
            fdet.write("</additional>\n")

    if options.testConfig:
        randomTrips.main(randomTrips.get_options(['-n', options.net, '--vehicle-class', 'rail', '--vclass', 'rail',
                                                  '--min-distance', str(minLength / 2.), '--fringe-factor', '40',
                                                  '--insertion-density', '1',
                                                  '-o', options.basename + '.trips.xml',
                                                  '-r', options.basename + '.rou.xml',
                                                  '--trip-attributes', 'departLane="best"',
                                                  '--fringe-start-attributes', 'departSpeed="max"',
                                                  '--validate', '--remove-loops']))
        subprocess.call([SUMO, '-C', options.sumocfg,
                         '-n', options.net,
                         '-r', options.basename + '.rou.xml',
                         '-a', ','.join([options.poi, options.stp] + ([options.det] if options.detectors else []))])

    return True


if __name__ == "__main__":
    if not main(get_options()):
        print("Error: Infrastructure data couldn't be imported as requested. "
              "Try the --verbose option to output more details on the failure.")
        sys.exit(1)
