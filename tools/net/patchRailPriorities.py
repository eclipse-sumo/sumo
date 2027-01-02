#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2007-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    patchRailPriorities.py
# @author  Jakob Erdmann
# @date    2026-03-28

"""
Identifies single-track routes and attempts to find sidings for passing in
opposite directions. For found sidings
- the routingType and priorities in the network are patched so that trains prefer driving on the right
- if there is a ptStop on the main line but not on the siding, a new ptStop is added

"""

import os
import sys
import subprocess
from collections import defaultdict
SUMO_HOME = os.environ.get('SUMO_HOME',
                           os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.append(os.path.join(SUMO_HOME, 'tools'))
sys.path.append(os.path.join(SUMO_HOME, 'tools', 'trigger'))
import sumolib  # noqa
from sumolib.options import ArgumentParser  # noqa
import sumolib.geomhelper as gh  # noqa
from sumolib.net import lane2edge  # noqa
from sumolib.miscutils import openz  # noqa
from createOvertakingReroutes import parseRoutes, findSwitches, findSidings, filterSidings  # noqa

try:
    sys.stdout.reconfigure(encoding='utf-8')
except:  # noqa
    pass

NETCONVERT = sumolib.checkBinary('netconvert')


def get_options(args=None):
    HALF_CPUS = os.cpu_count() // 2 if os.cpu_count() is not None else 1
    ap = ArgumentParser()
    ap.add_argument("-n", "--net-file", category="input", dest="netfile", required=True, type=ap.net_file,
                    help="the network to read lane and edge permissions")
    ap.add_argument("-r", "--route-files", category="input", dest="routes", type=ap.route_file_list,
                    help="The file to road routes from (can also be a ptline-file)")
    ap.add_argument("--max-track-dist", dest="maxTrackDist", metavar="FLOAT", default=60.0,
                    type=float, help="Maximum distance between parallel tracks when estimating without routes")
    ap.add_argument("-s", "--stop-file", category="input", dest="stopfile", type=ap.additional_file,
                    help="The file to road stops from")
    ap.add_argument("-o", "--output-file", category="output", dest="outfile", required=True, type=ap.net_file,
                    help="output network file")
    ap.add_argument("-p", "--patchfile-prefix", category="output", dest="prefix",
                    help="prefix for generated patch files")
    ap.add_argument("-O", "--stop-output", category="output", dest="stopOutput", type=ap.additional_file,
                    help="stop output file (requires stop-file)")
    ap.add_argument("--rt-use", default="4", dest="rtUse",
                    help="The routing type for edges that should be used (default '4')")
    ap.add_argument("--rt-avoid", default="0", dest="rtAvoid",
                    help="The routing type for edges that should be avoided (default '0')")
    ap.add_argument("--vclass", default="rail",
                    help="only consider edges which permit the given vehicle class")
    ap.add_argument("--min-length", dest="minLength", metavar="FLOAT", default=100.0,
                    type=float, help="minimum siding length")
    ap.add_argument("--max-length", dest="maxLength", metavar="FLOAT",
                    type=float, help="maximum siding length")
    ap.add_argument("--max-detour-factor", dest="maxDetour", metavar="FLOAT", default=2,
                    type=float, help="Maximum factor by which the siding may be longer than the main path")
    ap.add_argument("--min-priority", dest="minPrio", metavar="INT",
                    type=int, help="Minimum edge priority value to be eligible as siding")
    ap.add_argument("-x", "--exclude-usage", dest="excludeUsage", type=int,
                    help="Exclude all edges that are used at least INT times by loaded routes")
    ap.add_argument("-X", "--exclude-reverse-usage", dest="excludeRevUsage", type=int, default="1",
                    help="Exclude all edges that are used at least INT times in reverse by loaded routes")
    ap.add_argument("--reversal-penalty", dest="reversalPenalty", metavar="FLOAT", default=-1,
                    type=float, help="Set penalty for reversals, by default sidings with reversals are forbidden")
    ap.add_argument("--use-left", action="store_true", default=False, dest="useLeft",
                    help="Drive on the left instead of on the right")
    ap.add_argument("--add-stop-signals", action="store_true", default=False, dest="addStopSignals",
                    help="If a siding has a stop on the mainline, add signals in case they are missing")
    ap.add_argument("--add-signals", action="store_true", default=False, dest="addSignals",
                    help="Add missing signals regardless of stopping")
    ap.add_argument("--routing-threads", type=int, default=HALF_CPUS, dest="threads",
                    help="Perform routing on multiple threads")
    ap.add_argument("-v", "--verbose", action="store_true", default=False,
                    help="tell me what you are doing")
    options = ap.parse_args(args=args)

    options.routes = options.routes.split(',') if options.routes else []
    if options.prefix is None:
        options.prefix = sumolib.miscutils.getBaseName(options.outfile)
    options.edges_file = options.prefix + ".edg.xml"
    options.nodes_file = options.prefix + ".nod.xml"
    options.connections_file = options.prefix + ".con.xml"
    return options


def filterNoSignalidings(options, net, sidings, noSignal, stops, ignoreStops):
    """keep only sidings that have a signal or that have a stop on the main track"""
    sidings2 = {}
    signalNodes = set()
    for main, (rid, fromIndex, siding) in sidings.items():
        hasNoSignal = tuple(main) in noSignal
        if hasNoSignal and not ignoreStops and not any([e in stops for e in main]):
            continue
        sidings2[main] = (rid, fromIndex, siding)

        if hasNoSignal:
            last = net.getEdge(siding[-1])
            signalNodes.add(last.getToNode())
            first = net.getEdge(siding[0])
            signalNodes.add(first.getFromNode())

    return sidings2, signalNodes


def filterBidiSidings(options, net, sidings, edgeUsage):
    """keep only sidings where the main track is used in both directions"""
    sidings2 = {}
    for main, (rid, fromIndex, siding) in sidings.items():
        for eid in main:
            e = net.getEdge(eid)
            b = e.getBidi()
            if b is not None and edgeUsage.get(b.getID(), 0) > 0:
                sidings2[main] = (rid, fromIndex, siding)
                break
    return sidings2


def getGeom(net, edges):
    result = []
    for eid in edges:
        e = net.getEdge(eid)
        result += e.getShape(True)
    return result


def isSidingRight(net, main, siding):
    geom = getGeom(net, main)
    geom2 = getGeom(net, siding)
    mainOffsets = [gh.polygonOffsetWithMinimumDistanceToPoint(p, geom) for p in geom2]
    indices = [gh.indexAtShapeOffset(geom, of)[0] for of in mainOffsets]
    mainDirs = [gh.sub(geom[i + 1], geom[i]) if i is not None else None for i in indices]
    directions = []
    for i, p in enumerate(geom2):
        if indices[i] is not None:
            directions.append(gh.crossProduct2D(mainDirs[i], gh.sub(p, geom[indices[i]])))
    directions.sort()
    return directions[len(directions) // 2] < 0


def writePatches(options, net, sidings, edgeUsage, signalNodes):
    rTypes = dict()  # eid -> routingType
    for main, (rid, fromIndex, siding) in sidings.items():
        if isSidingRight(net, main, siding) != options.useLeft:
            rtMain = options.rtAvoid
            rtSiding = options.rtUse
        else:
            rtMain = options.rtUse
            rtSiding = options.rtAvoid
        for eid in main:
            e = net.getEdge(eid)
            b = e.getBidi()
            if b is not None and edgeUsage.get(b.getID(), 0) > 0:
                rTypes[eid] = rtMain
        for eid in siding:
            rTypes[eid] = rtSiding

    rTypes2 = dict()
    for eid, rt in rTypes.items():
        e = net.getEdge(eid)
        b = e.getBidi()
        if b is not None:
            if b.getID() not in rTypes:
                rTypes2[b.getID()] = rtMain if rt == rtSiding else rtSiding
    rTypes.update(rTypes2)

    with openz(options.edges_file, 'w') as outf:
        sumolib.writeXMLHeader(outf, "$Id$", "edges", schemaPath="edgediff_file.xsd", options=options)
        for eid in sorted(rTypes.keys()):
            routingType = rTypes[eid]
            outf.write('    <edge id="%s" priority="%s" routingType="%s"/>\n' % (
                eid, routingType, routingType))
        outf.write("</edges>\n")

    if signalNodes:
        with openz(options.nodes_file, 'w') as outf, openz(options.connections_file, 'w') as outf2:
            sumolib.writeXMLHeader(outf, "$Id$", "nodes", options=options)
            sumolib.writeXMLHeader(outf2, "$Id$", "connections", options=options)

            for n in sorted(signalNodes, key=lambda n: n.getID()):
                outf.write('    <node id="%s" type="rail_signal"/>\n' % n.getID())
                for inEdge in n.getIncoming():
                    for outEdge, conns in inEdge.getOutgoing().items():
                        for conn in conns:
                            if ((rTypes.get(inEdge.getID()) != options.rtUse and
                                 rTypes.get(outEdge.getID()) != options.rtUse)):
                                outf2.write('    <connection from="%s" to="%s" fromLane="%s" toLane="%s" uncontrolled="true"/>\n' % (  # noqa
                                            inEdge.getID(), outEdge.getID(),
                                            conn.getFromLane().getIndex(), conn.getToLane().getIndex()))
            outf.write("</nodes>\n")
            outf2.write("</connections>\n")


def getUnique(baseID, stopIDs):
    index = 1
    sid = baseID + '#%s' % index
    while sid in stopIDs:
        index += 1
        sid = baseID + '#%s' % index
    stopIDs.add(sid)
    return sid


def getClosest(net, stopEdge, startPos, endPos, siding):
    e = net.getEdge(stopEdge)
    if startPos < 0:
        startPos += e.getLength()
    if endPos < 0:
        endPos += e.getLength()
    pos = (startPos + endPos) / 2
    halfLength = (endPos - startPos) / 2
    x, y = gh.positionAtShapeOffset(e.getShape(True), pos)
    bestDist = 1e400
    bestEdge = None
    bestPos = None
    for sEdge in siding:
        se = net.getEdge(sEdge)
        sPos, dist = gh.polygonOffsetAndDistanceToPoint((x, y), se.getShape(True))
        if dist < bestDist:
            bestDist = dist
            bestEdge = sEdge
            bestPos = sPos

    bestLength = net.getEdge(bestEdge).getLength()
    return bestEdge, max(0, bestPos - halfLength), min(bestPos + halfLength, bestLength)


def writeStops(options, net, sidings, stopIDs, stops):
    if options.stopfile and options.stopOutput:
        sidingDict = defaultdict(set)  # mainEdge -> [siding, ]
        for main, (rid, fromIndex, siding) in sidings.items():
            for e in main:
                if e in stops:
                    sidingDict[e].add(siding)

        with openz(options.stopOutput, 'w') as outf:
            sumolib.writeXMLHeader(outf, "$Id$", "additional", options=options)
            # copy existing stops
            for stopsOnEdge in stops.values():
                for stop in stopsOnEdge:
                    outf.write(stop.toXML('    '))

            for stopEdge in sorted(sidingDict.keys()):
                for stop in stops[stopEdge]:
                    sidingEdges = set()
                    for siding in sidingDict[stopEdge]:
                        sid = getUnique(stop.id, stopIDs)
                        sidingEdge, startPos, endPos = getClosest(
                                net, stopEdge, float(stop.startPos), float(stop.endPos), siding)
                        if sidingEdge in sidingEdges:
                            continue
                        sidingEdges.add(sidingEdge)
                        name = (' name={}'.format(sumolib.xml.quoteattr(stop.attr_name))
                                if stop.attr_name is not None else '')
                        lines = ' lines="%s"' % stop.lines if stop.lines else ''
                        outf.write('    <%s id="%s" lane="%s_0" startPos="%.2f" endPos="%.2f"%s%s/>\n' % (
                            stop.name, sid, sidingEdge, startPos, endPos, name, lines))
            outf.write("</additional>\n")


def parseStops(options):
    stopIDs = set()
    stops = defaultdict(list)  # stopEdge -> object
    if options.stopfile:
        for stop in sumolib.xml.parse(options.stopfile, ['busStop', 'trainStop']):
            stops[lane2edge(stop.lane)].append(stop)
            stopIDs.add(stop.id)
    return stopIDs, stops


def findGeometricPairs(options, net):
    bidiEdges = [e for e in net.getEdges() if e.getBidi() is not None and e.allows(options.vclass)]
    nearest = {}
    for e1 in bidiEdges:
        s1 = e1.getShape(True)
        d1 = gh.sub(s1[-1], s1[0])
        mid = gh.positionAtShapeOffset(s1, e1.getLength() / 2.0)
        best, bestDist = None, options.maxTrackDist
        for e2 in bidiEdges:
            if e2 == e1 or e2 == e1.getBidi():
                continue
            s2 = e2.getShape(True)
            d2 = gh.sub(s2[-1], s2[0])
            if d1[0] * d2[0] + d1[1] * d2[1] <= 0:
                continue
            off, dist = gh.polygonOffsetAndDistanceToPoint(mid, s2)
            if 0 < off < e2.getLength() and dist < bestDist:
                best, bestDist = e2, dist
        if best is not None:
            nearest[e1.getID()] = best.getID()
    sidings, edgeUsage = {}, {}
    for eid1, eid2 in sorted(nearest.items()):
        b1 = net.getEdge(eid1).getBidi().getID()
        if nearest.get(eid2) == eid1 and eid1 < eid2 and eid1 < b1:
            sidings[(eid1,)] = ("geom", 0, (eid2,))
            edgeUsage[b1] = 1
    return sidings, edgeUsage


def main(options):
    net = sumolib.net.readNet(options.netfile)
    noSignal = None
    signalNodes = set()
    extraArgs = []

    stopIDs, stops = parseStops(options)
    if options.routes:
        routes, edgeUsage = parseRoutes(options)
        switches = findSwitches(options, routes, net)
        sidings, sidingRoutes = findSidings(options, routes, switches, net, edgeUsage)
        if options.addStopSignals or options.addSignals:
            noSignal = set()  # tuples of main-edges
        sidings = filterSidings(options, net, sidings, noSignal)
        sidings = filterBidiSidings(options, net, sidings, edgeUsage)
    else:
        sidings, edgeUsage = findGeometricPairs(options, net)
    # print("filteredBidi:\n", "\n".join(map(str, sidings.items())))

    if options.addStopSignals or options.addSignals:
        sidings, signalNodes = filterNoSignalidings(options, net, sidings, noSignal, stops, options.addSignals)
        # print("filteredNoSignal:\n", "\n".join(map(str, sidings.items())))
        if signalNodes:
            extraArgs += ['-n', options.nodes_file, '-x', options.connections_file]
        #  print("\n".join(map(str, sidings.items())))

    writePatches(options, net, sidings, edgeUsage, signalNodes)
    writeStops(options, net, sidings, stopIDs, stops)

    if options.verbose:
        print("Building new net")
    sys.stderr.flush()

    args = [NETCONVERT,
            '-s', options.netfile,
            '-e', options.edges_file,
            '-o', options.outfile] + extraArgs

    subprocess.call(args, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main(get_options())
