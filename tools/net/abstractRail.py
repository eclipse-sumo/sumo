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

# @file    abstractRail.py
# @author  Jakob Erdmann
# @author  Mirko Barthauer
# @date    2023-02-22

"""
Convert a geodetical rail network in a abstract (schematic) rail network.
If the network is segmented (stationDistricts.py), the resulting network will be
a hybrid of multiple schematic pieces being oriented in a roughly geodetical manner
"""
from __future__ import absolute_import
from __future__ import print_function
import os
import sys
import subprocess
import numpy as np
import math
import time
import scipy.optimize as opt
from collections import defaultdict
from heapq import heappush, heappop
SUMO_HOME = os.environ.get('SUMO_HOME',
                           os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.append(os.path.join(SUMO_HOME, 'tools'))
import sumolib  # noqa
from sumolib.options import ArgumentParser  # noqa
from sumolib.miscutils import Colorgen  # noqa
import sumolib.geomhelper as gh  # noqa

try:
    sys.stdout.reconfigure(encoding='utf-8')
except:  # noqa
    pass

INTERSECT_RANGE = 1e5
COMPRESSION_WEIGHT = 0.01
STRAIGHT_WEIGHT = 2
OTHER_WEIGHT = 1
REGION_ALIGN_WEIGHT = 10.0
REGION_BRANCH_PERP_WEIGHT = 1.0
REGION_OTHER_PERP_WEIGHT = 1.5
REGION_SPACING_WEIGHT = 1.0
REGION_EVEN_WEIGHT = 0.5
REGION_MAX_GAP_WEIGHT = 0.5
REGION_ANCHOR_WEIGHT = 1e-3
REGION_OVERLAP_MAX_ITERS = 20

NETCONVERT = sumolib.checkBinary('netconvert')
STATION_DISTRICTS = os.path.join(SUMO_HOME, 'tools', 'district', 'stationDistricts.py')


def get_options():
    ap = ArgumentParser()
    ap.add_argument("-v", "--verbose", action="store_true", default=False,
                    help="tell me what you are doing")
    ap.add_argument("-n", "--net-file", category="input", dest="netfile", required=True, type=ap.net_file,
                    help="the network to read lane and edge permissions")
    ap.add_argument("-s", "--stop-file", category="input", dest="stopfile", required=True, type=ap.additional_file,
                    help="the additional file with stops")
    ap.add_argument("-a", "--region-file", category="input", dest="regionfile", type=ap.additional_file,
                    help="Load network regions from additional file (as taz elements)")
    ap.add_argument("-o", "--output-prefix", category="output", dest="prefix", required=True, type=ap.file,
                    help="output prefix for patch files")
    ap.add_argument("--split", action="store_true", default=False,
                    help="automatically create a region file from the loaded stops,"
                    + " automatically split the network if needed")
    ap.add_argument("--filter-regions", dest="filterRegions",
                    help="filter regions by name or id")
    ap.add_argument("--main-stops", dest="mainStops",
                    help="determine main direction from stops names or ids")
    ap.add_argument("--keep-all", action="store_true", dest="keepAll", default=False,
                    help="keep original regions outside the filtered regions")
    ap.add_argument("--horizontal", action="store_true", dest="horizontal", default=False,
                    help="output shapes roughly aligned along the horizontal")
    ap.add_argument("--optimize-regions", action="store_true", dest="optimizeRegions", default=False,
                    help="optimize positions and angles of split regions")
    ap.add_argument("--region-angle", type=float, default=45, dest="regionAngle",
                    help="angle step in degrees for rounding region orientations when optimizing regions")
    ap.add_argument("--region-spacing", type=float, default=100, dest="regionSpacing",
                    help="minimum spacing between adjacent regions when optimizing regions")
    ap.add_argument("--track-offset", type=float, default=20, dest="trackOffset",
                    help="default distance between parallel tracks")
    ap.add_argument("--track-length", type=float, default=20, dest="trackLength",
                    help="maximum length of track pieces")
    ap.add_argument("--time-limit", type=float, dest="timeLimit",
                    help="time limit per region")
    ap.add_argument("--max-iter", type=int, dest="maxIter",
                    help="maximum number of solver iterations per region")
    ap.add_argument("--skip-large", type=int, dest="skipLarge",
                    help="skip regions require more than the given number of constraints")
    ap.add_argument("--skip-yopt", action="store_true", dest="skipYOpt", default=False,
                    help="do not optimize the track offsets")
    ap.add_argument("--skip-building", action="store_true", dest="skipBuilding", default=False,
                    help="do not call netconvert with the patch files")
    ap.add_argument("--extra-verbose", action="store_true", default=False, dest="verbose2",
                    help="tell me more about what you are doing")
    options = ap.parse_args()

    if options.regionfile and options.split:
        ap.print_help()
        ap.exit("Error! Only one of the options --split or --region-file may be given")
    if options.regionAngle < 0:
        ap.exit("Error! --region-angle must be non-negative")
    if options.regionSpacing < 0:
        ap.exit("Error! --region-spacing must be non-negative")

    if options.mainStops:
        options.mainStops = set(options.mainStops.split(','))

    options.output_nodes = options.prefix + ".nod.xml"
    options.output_edges = options.prefix + ".edg.xml"
    options.output_net = options.prefix + ".net.xml"

    options.filterRegions = set(options.filterRegions.split(",")) if options.filterRegions else set()

    return options


def loadRegions(options, net):
    regions = dict()
    if options.regionfile:
        for taz in sumolib.xml.parse(options.regionfile, 'taz'):
            name = taz.attr_name
            if (options.filterRegions
                and name not in options.filterRegions
                    and taz.id not in options.filterRegions):
                continue
            edgeIDs = set()
            if taz.edges is not None:
                edgeIDs.update(taz.edges.split())
            else:
                edgeIDs.update([tazSink.id for tazSink in taz.tazSink])
                edgeIDs.update([tazSource.id for tazSource in taz.tazSource])
            regions[name] = [net.getEdge(e) for e in edgeIDs if net.hasEdge(e)]
    else:
        regions['ALL'] = list(net.getEdges())
    return regions


def filterBidi(edges):
    return [e for e in edges if e.getBidi() is None or e.getID() < e.getBidi().getID()]


def initShapes(edges, nodeCoords, edgeShapes):
    nodes = getNodes(edges)

    for node in nodes:
        nodeCoords[node.getID()] = node.getCoord()

    for edge in edges:
        edgeShapes[edge.getID()] = edge.getShape(True)


def getStops(stopfile, net):
    stops = dict()  # edgeID -> (stopID, stopName, start, end)
    for stop in sumolib.xml.parse(stopfile, ['busStop', 'trainStop']):
        edgeID = stop.lane.rsplit('_', 1)[0]
        if not net.hasEdge(edgeID):
            sys.stderr.write("Warning: Unknown stop edge '%s'" % edgeID)
            continue
        edge = net.getEdge(edgeID)
        startPos = float(stop.startPos)
        endPos = float(stop.endPos)
        if startPos < 0:
            startPos += edge.getLength()
            if startPos < 0:
                startPos = 0
        if startPos >= edge.getLength():
            startPos = edge.getLength()
        if endPos < 0:
            endPos += edge.getLength()
            if endPos < 0:
                endPos = 0
        if endPos >= edge.getLength():
            endPos = edge.getLength()

        expectedLength = min(50, edge.getLength())
        if endPos - startPos < expectedLength:
            mid = (endPos + startPos) / 2
            startPos = max(0, mid - expectedLength)
            endPos = min(edge.getLength(), mid + expectedLength)
        stops[edgeID] = (stop.id, stop.getAttributeSecure("attr_name", stop.id),
                         startPos, endPos)
    return stops


def findMainline(options, name, net, edges, stops):
    """use platforms to determine mainline orientation"""
    knownEdges = set([e.getID() for e in edges])

    angles = []
    for edgeID, (stopID, stopName, startPos, endPos) in stops.items():
        if options.mainStops and stopID not in options.mainStops and stopName not in options.mainStops:
            continue
        if edgeID not in knownEdges:
            continue
        edge = net.getEdge(edgeID)
        begCoord = gh.positionAtShapeOffset(edge.getShape(), startPos)
        endCoord = gh.positionAtShapeOffset(edge.getShape(), endPos)
        assert (startPos != endPos)
        assert (begCoord != endCoord)
        angle = gh.angleTo2D(begCoord, endCoord)
        if 180 < gh.naviDegree(angle) <= 360:
            angle -= math.pi
            begCoord, endCoord = endCoord, begCoord
        angles.append((angle, (begCoord, endCoord)))

    if not angles:
        print("Warning: No stops loaded for region '%s'. Using median edge angle instead" % name, file=sys.stderr)
        for edge in edges:
            begCoord = edge.getShape()[0]
            endCoord = edge.getShape()[-1]
            angles.append((gh.angleTo2D(begCoord, endCoord), (begCoord, endCoord)))

    angles.sort()
    mainLine = angles[int(len(angles) / 2)][1]

    if options.verbose2:
        print("mainLine=", shapeStr(mainLine))

    return mainLine


def getNodes(edges):
    nodes = set()
    for edge in edges:
        nodes.add(edge.getFromNode())
        nodes.add(edge.getToNode())
    return nodes


def rotateByMainLine(mainLine, edges, nodeCoords, edgeShapes, reverse,
                     horizontal=False, multiRegions=False):
    center = mainLine[0]
    angle = gh.angleTo2D(mainLine[0], mainLine[1])
    nodes = getNodes(edges)

    if reverse:
        def transform(coord):
            if not horizontal:
                coord = gh.rotateAround2D(coord, angle, (0, 0))
            if multiRegions or not horizontal:
                coord = gh.add(coord, center)
            return coord
    else:
        def transform(coord):
            coord = gh.sub(coord, center)
            coord = gh.rotateAround2D(coord, -angle, (0, 0))
            return coord

    for node in nodes:
        coord = nodeCoords[node.getID()]
        nodeCoords[node.getID()] = transform(coord)

    for edge in edges:
        shape = edgeShapes[edge.getID()]
        edgeShapes[edge.getID()] = [transform(coord) for coord in shape]


def getEdgeOrdering(edgeIDs, ordering, useOutgoing):
    result = []
    for vN in ordering:
        if isinstance(vN, sumolib.net.edge.Edge):
            result.append(vN.getID())
        else:
            edges = vN.getOutgoing() if useOutgoing else vN.getIncoming()
            # filter bidi
            edges = [e.getID() for e in edges if e.getID() in edgeIDs]
            if len(edges) == 1:
                result.append(edges[0])
            else:
                result.append(None)
    return result


def differentOrderings(edgeIDs, o1, o2):
    """
    check whether two orderings are different
    """
    if o2 is None or len(o1) != len(o2):
        return True

    # convert node to edge (two possibilities for each ordering)
    o1a = getEdgeOrdering(edgeIDs, o1, True)
    o1b = getEdgeOrdering(edgeIDs, o1, False)
    o2a = getEdgeOrdering(edgeIDs, o2, True)
    o2b = getEdgeOrdering(edgeIDs, o2, False)

    for o1x in [o1a, o1b]:
        for o2x in [o2a, o2b]:
            if o1x == o2x:
                return False
    return True


def computeTrackOrdering(options, mainLine, edges, nodeCoords, edgeShapes, region):
    """
    precondition: network is rotated so that the mainLine is on the horizontal
    for each x-value we imagine a vertical line and find all the edges that intersect
    this gives a list of track orderings
    Then we try to assign integers for each edge that are consistent with this ordering
    """

    # step 1: find ordering constraints
    orderings = []
    nodes = getNodes(edges)
    edgeIDs = set([e.getID() for e in edges])
    xyNodes = [(nodeCoords[n.getID()], n) for n in nodes]
    xyNodes.sort(key=lambda x: x[0][0])

    prevOrdering = None
    sameOrdering = []
    for (x, y), node in xyNodes:
        node._newX = x
        vertical = [(x, -INTERSECT_RANGE), (x, INTERSECT_RANGE)]
        ordering = []
        for edge in edges:
            if edge.getFromNode() == node or edge.getToNode() == node:
                continue
            shape = edgeShapes[edge.getID()]
            intersects = gh.intersectsAtLengths2D(vertical, shape)
            intersects = [i - INTERSECT_RANGE for i in intersects]
            # intersects now holds y-values
            if len(intersects) == 1:
                ordering.append((intersects[0], edge))
            elif len(intersects) > 1:
                sys.stderr.write(("Cannot compute track ordering for edge '%s'" +
                                  " because it runs orthogonal to the main line (intersects: %s)\n") % (
                    edge.getID(), intersects))
                # print("vertical=%s %s=%s" % (shapeStr(vertical), edge.getID(), shapeStr(shape)))

        if ordering:
            # also append the actual node before sorting
            ordering.append((y, node))
            ordering.sort(key=lambda x: x[0])
            ordering = [vn for y, vn in ordering]

            if differentOrderings(edgeIDs, ordering, prevOrdering):
                orderings.append((node.getID(), ordering))
                prevOrdering = ordering
                if options.verbose2:
                    print(x, list(map(lambda vn: vn.getID(), ordering)))
            else:
                sameOrdering.append((prevOrdering, ordering))
                if options.verbose2:
                    print("sameOrdering:", prevOrdering, ordering)

    # step 3:
    nodeYValues = optimizeTrackOrder(options, edges, nodes, orderings, nodeCoords, region)

    # step 4: apply yValues to virtual nodes that were skipped
    if nodeYValues:
        for prevOrdering, ordering in sameOrdering:
            for n1, n2 in zip(prevOrdering, ordering):
                nodeYValues[n2] = nodeYValues[n1]

    if options.verbose2:
        for k, v in nodeYValues.items():
            print(k.getID(), v)
    return nodeYValues


def optimizeTrackOrder(options, edges, nodes, orderings, nodeCoords, region):
    constrainedEdges = set()
    for _, ordering in orderings:
        for vNode in ordering:
            if isinstance(vNode, sumolib.net.edge.Edge):
                constrainedEdges.add(vNode)

    # every node and every edge is assigned a single y-values
    generalizedNodes = list(nodes) + list(constrainedEdges)
    generalizedNodes.sort(key=lambda n: n.getID())
    nodeIndex = dict((n, i) for i, n in enumerate(generalizedNodes))

    # collect ordering constraints for nodes and virtual nodes
    yOrderConstraints = []
    for nodeID, ordering in orderings:
        for vNode, vNode2 in zip(ordering[:-1], ordering[1:]):
            yOrderConstraints.append((nodeIndex[vNode], nodeIndex[vNode2]))

    # collect constraints for keeping edges parallel
    yPrios = []
    ySimilarConstraints = []
    for edge in edges:
        angle = gh.angleTo2D(nodeCoords[edge.getFromNode().getID()], nodeCoords[edge.getToNode().getID()])
        straight = min(abs(angle), abs(angle - math.pi)) < np.deg2rad(10)
        if edge in constrainedEdges:
            numConstraints = 2
            ySimilarConstraints.append((nodeIndex[edge.getFromNode()], nodeIndex[edge]))
            ySimilarConstraints.append((nodeIndex[edge.getToNode()], nodeIndex[edge]))
        else:
            numConstraints = 1
            ySimilarConstraints.append((nodeIndex[edge.getFromNode()], nodeIndex[edge.getToNode()]))
        yPrios += [2 if straight else 1] * numConstraints

    k = len(generalizedNodes)
    m = len(ySimilarConstraints)
    m2 = m * 2
    # n: number of variables
    n = k + m
    # q: number of equations:
    #   2 per ySame constraint to minimize the absolute difference and one per elementary ordering constraint
    q = m2 + len(yOrderConstraints)

    # we use m slack variables for the differences between y-values (one per edge)
    # x2 =  [x, s]

    b_ub = [0] * m2 + [-options.trackOffset] * len(yOrderConstraints)
    A_ub = np.zeros((q, n))

    row = 0
    # encode inequalities for slack variables (minimize differences)
    for slackI, (fromI, toI) in enumerate(ySimilarConstraints):
        slackI += k
        A_ub[row][fromI] = 1
        A_ub[row][toI] = -1
        A_ub[row][slackI] = -1
        row += 1
        A_ub[row][fromI] = -1
        A_ub[row][toI] = 1
        A_ub[row][slackI] = -1
        row += 1

    # encode inequalities for ordering
    for index1, index2 in yOrderConstraints:
        A_ub[row][index1] = 1
        A_ub[row][index2] = -1
        row += 1

    # minimization objective (only minimize slack variables)
    c = [COMPRESSION_WEIGHT] * k + yPrios

    if options.verbose2:
        print("k=%s" % k)
        print("m=%s" % m)
        print("q=%s" % q)
        print("A_ub (%s) %s" % (A_ub.shape, A_ub))
        print("b_ub (%s) %s" % (len(b_ub), b_ub))
        print("c (%s) %s" % (len(c), c))

    if options.skipLarge and q > options.skipLarge:
        sys.stderr.write("Skipping optimization with %s inequalities\n" % q)
        return dict()

    linProgOpts = {}
    started = time.time()
    if options.verbose:
        print("Starting optimization with %s inequalities" % q)

    if options.verbose2:
        linProgOpts["disp"] = True

    if options.timeLimit:
        linProgOpts["time_limit"] = options.timeLimit

    if options.maxIter:
        linProgOpts["maxiter"] = options.maxIter

    res = opt.linprog(c, A_ub=A_ub, b_ub=b_ub, options=linProgOpts)

    if not res.success:
        sys.stderr.write("Optimization failed for region %s\n" % region)
        return dict()

    if options.verbose:
        if options.verbose:
            score = np.dot(res.x, c)
            runtime = time.time() - started
            print("Optimization succeeded after %ss (score=%s)" % (runtime, score))
        if options.verbose2:
            print(res.x)
    yValues = res.x[:k]  # cut of slack variables
    # print(yValues)

    nodeYValues = dict([(vNode, yValues[i]) for vNode, i in nodeIndex.items()])
    return nodeYValues


def patchShapes(options, edges, nodeCoords, edgeShapes, nodeYValues):
    nodes = getNodes(edges)

    # patch node y-values
    edgeYValues = defaultdict(list)
    for node in nodes:
        coord = nodeCoords[node.getID()]
        nodeCoords[node.getID()] = (coord[0], nodeYValues[node])

    # compute inner edge shape points (0 or 2 per edge)
    for vNode, y in nodeYValues.items():
        if vNode not in nodes:
            fromID = vNode.getFromNode().getID()
            toID = vNode.getToNode().getID()
            x1, y1 = nodeCoords[fromID]
            x2, y2 = nodeCoords[toID]
            xDelta = x2 - x1
            length = abs(xDelta)
            yDelta1 = abs(y1 - y)
            yDelta2 = abs(y2 - y)
            xOffset1 = min(yDelta1, length / 2)
            xOffset2 = min(yDelta2, length / 2)
            sign = 1 if x2 > x1 else -1
            edgeYValues[vNode.getID()].append((x1 + xOffset1 * sign, y))
            edgeYValues[vNode.getID()].append((x2 - xOffset2 * sign, y))

    # set edge shapes
    for edge in edges:
        edgeID = edge.getID()
        fromCoord = nodeCoords[edge.getFromNode().getID()]
        toCoord = nodeCoords[edge.getToNode().getID()]
        shape = [fromCoord, toCoord]
        if edgeID in edgeYValues:
            for coord in edgeYValues[edgeID]:
                shape.append(coord)
            shape.sort()
            if fromCoord[0] > toCoord[0]:
                shape = list(reversed(shape))
        edgeShapes[edgeID] = shape


def patchXValues(options, edges, nodeCoords, edgeShapes):
    nodes = getNodes(edges)
    xValues = set()
    for node in nodes:
        xValues.add(nodeCoords[node.getID()][0])
    for edge in edges:
        xValues.update([c[0] for c in edgeShapes[edge.getID()]])

    xValues = sorted(list(xValues))
    xValues2 = list(xValues)
    baseRank = getIndexOfClosestToZero(xValues)
    for i in range(len(xValues2) - 1):
        dist = xValues2[i + 1] - xValues2[i]
        if dist > options.trackLength:
            for j in range(i + 1):
                xValues2[j] += dist - options.trackLength
    # shift the central point back to 0
    shift = xValues2[baseRank]
    xValues2 = [x - shift for x in xValues2]
    xMap = dict(zip(xValues, xValues2))

    for node in nodes:
        coord = nodeCoords[node.getID()]
        nodeCoords[node.getID()] = (xMap[coord[0]], coord[1])
    for edge in edges:
        shape = edgeShapes[edge.getID()]
        edgeShapes[edge.getID()] = [(xMap[c[0]], c[1]) for c in shape]


def getIndexOfClosestToZero(values):
    result = None
    bestValue = 1e100
    for i, v in enumerate(values):
        if abs(v) < bestValue:
            result = i
            bestValue = abs(v)
    return result


def canonicalAxis(angle):
    """Reduce an orientation angle modulo pi into [0, pi)."""
    a = angle % math.pi
    if math.pi - a < 1e-9:
        a = 0.0
    return a


def angleDiffModPi(a, b):
    d = abs(canonicalAxis(a) - canonicalAxis(b))
    return min(d, math.pi - d)


def roundRegionAngle(origAngle, options):
    if options.horizontal:
        return 0.0
    if options.regionAngle > 0:
        step = math.radians(options.regionAngle)
        return round(origAngle / step) * step
    return origAngle


def directionalExtent(pts, mid, direction):
    dx, dy = direction
    mx, my = mid
    projs = [(p[0] - mx) * dx + (p[1] - my) * dy for p in pts]
    return min(projs), max(projs)


def regionsSeparated(ptsI, centerI, midI, ptsJ, centerJ, midJ, axes, margin):
    for ax in axes:
        minI, maxI = directionalExtent(ptsI, midI, ax)
        minJ, maxJ = directionalExtent(ptsJ, midJ, ax)
        piLo = centerI[0] * ax[0] + centerI[1] * ax[1] + minI
        piHi = centerI[0] * ax[0] + centerI[1] * ax[1] + maxI
        pjLo = centerJ[0] * ax[0] + centerJ[1] * ax[1] + minJ
        pjHi = centerJ[0] * ax[0] + centerJ[1] * ax[1] + maxJ
        if piHi + margin <= pjLo + 1e-5 or pjHi + margin <= piLo + 1e-5:
            return True
    return False


def findRegionAdjacencies(net, regions, regData):
    """Find adjacent region pairs via shared nodes and unassigned connecting tracks."""
    nodeToRegs = defaultdict(list)
    assignedEdgeIDs = set()
    for idx, data in enumerate(regData):
        for nid in sorted(data["rotNC"].keys()):
            nodeToRegs[nid].append(idx)
        for edge in regions[data["name"]]:
            assignedEdgeIDs.add(edge.getID())
            if edge.getBidi():
                assignedEdgeIDs.add(edge.getBidi().getID())

    adjShared = defaultdict(list)
    for nid in sorted(nodeToRegs.keys()):
        rlist = nodeToRegs[nid]
        if len(rlist) > 1:
            for a in range(len(rlist)):
                for b in range(a + 1, len(rlist)):
                    i, j = min(rlist[a], rlist[b]), max(rlist[a], rlist[b])
                    adjShared[(i, j)].append(nid)

    # Multi-source Dijkstra across unassigned edges detects adjacency for sparse region files
    nodeOwner = {}
    heap = []
    for nid, rlist in sorted(nodeToRegs.items()):
        if len(rlist) == 1:
            nodeOwner[nid] = rlist[0]
            node = net.getNode(nid)
            hasUnassigned = any(
                e.getID() not in assignedEdgeIDs
                for e in list(node.getOutgoing()) + list(node.getIncoming())
            )
            if hasUnassigned:
                heappush(heap, (0.0, nid, rlist[0]))

    visited = set()
    while heap:
        dist, nid, owner = heappop(heap)
        if nid in visited:
            continue
        visited.add(nid)
        node = net.getNode(nid)
        for edge in list(node.getOutgoing()) + list(node.getIncoming()):
            if edge.getID() in assignedEdgeIDs:
                continue
            other = edge.getToNode() if edge.getFromNode() == node else edge.getFromNode()
            otherID = other.getID()
            if otherID in nodeToRegs:
                for otherReg in nodeToRegs[otherID]:
                    if otherReg != owner:
                        pair = (min(owner, otherReg), max(owner, otherReg))
                        if pair not in adjShared:
                            adjShared[pair] = []
            elif otherID not in nodeOwner:
                nodeOwner[otherID] = owner
                heappush(heap, (dist + edge.getLength(), otherID, owner))
            elif nodeOwner[otherID] != owner:
                otherReg = nodeOwner[otherID]
                pair = (min(owner, otherReg), max(owner, otherReg))
                if pair not in adjShared:
                    adjShared[pair] = []

    return adjShared


def selectAlignedRegionPairs(regData, adjPairs):
    """Select mutual best-aligned longitudinal neighbors for regions sharing a canonical axis."""
    bestSide = {}
    candidates = {}
    for i, j in adjPairs:
        di, dj = regData[i], regData[j]
        if angleDiffModPi(di["axis"], dj["axis"]) >= 1e-6:
            continue
        u = (math.cos(di["axis"]), math.sin(di["axis"]))
        n = (-math.sin(di["axis"]), math.cos(di["axis"]))
        ox = dj["origCenter"][0] - di["origCenter"][0]
        oy = dj["origCenter"][1] - di["origCenter"][1]
        alongU = ox * u[0] + oy * u[1]
        alongN = ox * n[0] + oy * n[1]
        if abs(alongU) < 1e-6 or abs(alongU) < abs(alongN):
            continue
        slope = abs(alongN) / abs(alongU)
        dist = math.hypot(ox, oy)
        sgn = 1 if alongU > 0 else -1
        candidates[(i, j)] = (u, n, sgn)
        if (i, sgn) not in bestSide or (slope, dist, j) < bestSide[(i, sgn)]:
            bestSide[(i, sgn)] = (slope, dist, j)
        if (j, -sgn) not in bestSide or (slope, dist, i) < bestSide[(j, -sgn)]:
            bestSide[(j, -sgn)] = (slope, dist, i)

    alignedMap = {}
    for (i, j), val in candidates.items():
        sgn = val[2]
        if (bestSide.get((i, sgn), (None, None, None))[2] == j
                and bestSide.get((j, -sgn), (None, None, None))[2] == i):
            alignedMap[(i, j)] = val
    return alignedMap


def nonAdjacentSepDirection(di, dj):
    ox = dj["origCenter"][0] - di["origCenter"][0]
    oy = dj["origCenter"][1] - di["origCenter"][1]
    odist = math.hypot(ox, oy)
    if odist < 1e-6:
        return (1.0, 0.0)
    if angleDiffModPi(di["axis"], dj["axis"]) < 1e-6:
        u = (math.cos(di["axis"]), math.sin(di["axis"]))
        n = (-math.sin(di["axis"]), math.cos(di["axis"]))
        alongU = ox * u[0] + oy * u[1]
        alongN = ox * n[0] + oy * n[1]
        if abs(alongN) > 1e-6 and abs(alongN) >= 0.5 * abs(alongU):
            sgn = 1.0 if alongN > 0 else -1.0
            return (sgn * n[0], sgn * n[1])
        if abs(alongU) > 1e-6:
            sgn = 1.0 if alongU > 0 else -1.0
            return (sgn * u[0], sgn * u[1])
    return (ox / odist, oy / odist)


def solveRegionPositions(options, regData, adjShared, alignedMap, extraSepPairs):
    """Solve a linear program for region center positions with alignment and spacing constraints."""
    R = len(regData)
    adjPairs = sorted(adjShared.keys())
    spacing = options.regionSpacing

    # Union-find over aligned chains so same-chain shortcut edges are not pushed sideways
    parent = list(range(R))

    def findComp(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, j in alignedMap:
        parent[findComp(i)] = findComp(j)

    adjSpecs = []
    extraHard = []
    for i, j in adjPairs:
        di, dj = regData[i], regData[j]
        ox = dj["origCenter"][0] - di["origCenter"][0]
        oy = dj["origCenter"][1] - di["origCenter"][1]
        odist = math.hypot(ox, oy)
        if odist < 1e-6:
            ox, oy, odist = 1.0, 0.0, 1.0
        shared = adjShared[(i, j)]
        if shared:
            bi = (
                sum(di["rotNC"][v][0] - di["rotMid"][0] for v in shared) / len(shared),
                sum(di["rotNC"][v][1] - di["rotMid"][1] for v in shared) / len(shared),
            )
            bj = (
                sum(dj["rotNC"][v][0] - dj["rotMid"][0] for v in shared) / len(shared),
                sum(dj["rotNC"][v][1] - dj["rotMid"][1] for v in shared) / len(shared),
            )
        else:
            bi = (0.0, 0.0)
            bj = (0.0, 0.0)

        sameAx = angleDiffModPi(di["axis"], dj["axis"]) < 1e-6
        branch = False
        if (i, j) in alignedMap:
            u, n, sgn = alignedMap[(i, j)]
            d = (sgn * u[0], sgn * u[1])
            p = n
            aligned = True
        elif sameAx:
            u = (math.cos(di["axis"]), math.sin(di["axis"]))
            n = (-math.sin(di["axis"]), math.cos(di["axis"]))
            alongU = ox * u[0] + oy * u[1]
            alongN = ox * n[0] + oy * n[1]
            if abs(alongU) >= abs(alongN):
                sgnU = 1.0 if alongU >= 0 else -1.0
                d = (sgnU * u[0], sgnU * u[1])
                if findComp(i) != findComp(j) and abs(alongN) > 1e-3 * abs(alongU):
                    sgnN = 1.0 if alongN >= 0 else -1.0
                    p = (sgnN * n[0], sgnN * n[1])
                    _, extMaxIN = directionalExtent(di["pts"], di["rotMid"], p)
                    extMinJN, _ = directionalExtent(dj["pts"], dj["rotMid"], p)
                    extraHard.append((i, j, p, extMaxIN - extMinJN, spacing))
                    branch = True
                else:
                    p = n
                aligned = False
            else:
                sgnN = 1.0 if alongN >= 0 else -1.0
                d = (sgnN * n[0], sgnN * n[1])
                p = u
                aligned = False
        else:
            d = (ox / odist, oy / odist)
            p = (-d[1], d[0])
            aligned = False

        _, extMaxI = directionalExtent(di["pts"], di["rotMid"], d)
        extMinJ, _ = directionalExtent(dj["pts"], dj["rotMid"], d)
        alignOff = p[0] * (bj[0] - bi[0]) + p[1] * (bj[1] - bi[1])
        adjSpecs.append({
            "i": i,
            "j": j,
            "d": d,
            "p": p,
            "bodySpan": extMaxI - extMinJ,
            "aligned": aligned,
            "branch": branch,
            "alignOff": alignOff,
        })

    E = len(adjSpecs)
    incEdges = defaultdict(list)
    for eIdx, sp in enumerate(adjSpecs):
        incEdges[sp["i"]].append(eIdx)
        incEdges[sp["j"]].append(eIdx)
    evenPairs = []
    for r in sorted(incEdges.keys()):
        elist = incEdges[r]
        for e1, e2 in zip(elist[:-1], elist[1:]):
            evenPairs.append((e1, e2))

    cur = 2 * R
    idxAlign = list(range(cur, cur + E))
    cur += E
    idxEven = list(range(cur, cur + len(evenPairs)))
    cur += len(evenPairs)
    idxMaxGap = cur
    cur += 1
    idxAnchorX = list(range(cur, cur + R))
    cur += R
    idxAnchorY = list(range(cur, cur + R))
    cur += R
    nVars = cur

    q = 4 * E + len(extraHard) + 2 * len(evenPairs) + len(extraSepPairs) + 4 * R
    if options.skipLarge and q > options.skipLarge:
        sys.stderr.write("Skipping region optimization with %s inequalities\n" % q)
        return None

    c = np.zeros(nVars)
    A_ub = np.zeros((q, nVars))
    b_ub = np.zeros(q)
    row = [0]

    def addUb(coeffs, rhs):
        rIdx = row[0]
        for k, v in coeffs:
            A_ub[rIdx][k] += v
        b_ub[rIdx] = rhs
        row[0] += 1

    anchorWeight = REGION_ANCHOR_WEIGHT / max(1, R)
    for eIdx, sp in enumerate(adjSpecs):
        i, j = sp["i"], sp["j"]
        dx, dy = sp["d"]
        px, py = sp["p"]
        span = sp["bodySpan"]
        # Minimum non-overlap clearance along d
        addUb([(i, dx), (R + i, dy), (j, -dx), (R + j, -dy)], -(span + spacing))
        # Minimize gap along d
        c[j] += REGION_SPACING_WEIGHT * dx
        c[R + j] += REGION_SPACING_WEIGHT * dy
        c[i] -= REGION_SPACING_WEIGHT * dx
        c[R + i] -= REGION_SPACING_WEIGHT * dy
        # Track maximum inter-region gap
        addUb([(j, dx), (R + j, dy), (i, -dx), (R + i, -dy), (idxMaxGap, -1.0)], span)
        # Minimize alignment or perpendicular deviation
        if sp["aligned"]:
            weight = REGION_ALIGN_WEIGHT
        elif sp["branch"]:
            weight = REGION_BRANCH_PERP_WEIGHT
        else:
            weight = REGION_OTHER_PERP_WEIGHT
        c[idxAlign[eIdx]] += weight
        addUb([(j, px), (R + j, py), (i, -px), (R + i, -py), (idxAlign[eIdx], -1.0)], -sp["alignOff"])
        addUb([(j, -px), (R + j, -py), (i, px), (R + i, py), (idxAlign[eIdx], -1.0)], sp["alignOff"])

    for i, j, pdir, spanN, minGap in extraHard:
        addUb([(i, pdir[0]), (R + i, pdir[1]), (j, -pdir[0]), (R + j, -pdir[1])], -(spanN + minGap))

    c[idxMaxGap] += REGION_MAX_GAP_WEIGHT
    for epIdx, (e1, e2) in enumerate(evenPairs):
        sp1, sp2 = adjSpecs[e1], adjSpecs[e2]
        c[idxEven[epIdx]] += REGION_EVEN_WEIGHT
        coeffs1 = [
            (sp1["j"], sp1["d"][0]), (R + sp1["j"], sp1["d"][1]),
            (sp1["i"], -sp1["d"][0]), (R + sp1["i"], -sp1["d"][1]),
            (sp2["j"], -sp2["d"][0]), (R + sp2["j"], -sp2["d"][1]),
            (sp2["i"], sp2["d"][0]), (R + sp2["i"], sp2["d"][1]),
            (idxEven[epIdx], -1.0),
        ]
        addUb(coeffs1, sp1["bodySpan"] - sp2["bodySpan"])
        coeffs2 = [(k, -v if k != idxEven[epIdx] else v) for k, v in coeffs1]
        addUb(coeffs2, sp2["bodySpan"] - sp1["bodySpan"])

    for i, j in extraSepPairs:
        di, dj = regData[i], regData[j]
        d = nonAdjacentSepDirection(di, dj)
        _, extMaxI = directionalExtent(di["pts"], di["rotMid"], d)
        extMinJ, _ = directionalExtent(dj["pts"], dj["rotMid"], d)
        addUb([(i, d[0]), (R + i, d[1]), (j, -d[0]), (R + j, -d[1])], -(extMaxI - extMinJ + spacing))

    for i in range(R):
        ox, oy = regData[i]["origCenter"]
        c[idxAnchorX[i]] += anchorWeight
        c[idxAnchorY[i]] += anchorWeight
        addUb([(i, 1.0), (idxAnchorX[i], -1.0)], ox)
        addUb([(i, -1.0), (idxAnchorX[i], -1.0)], -ox)
        addUb([(R + i, 1.0), (idxAnchorY[i], -1.0)], oy)
        addUb([(R + i, -1.0), (idxAnchorY[i], -1.0)], -oy)

    linProgOpts = {}
    if options.verbose2:
        linProgOpts["disp"] = True
    if options.timeLimit:
        linProgOpts["time_limit"] = options.timeLimit
    if options.maxIter:
        linProgOpts["maxiter"] = options.maxIter

    bounds = [(None, None)] * (2 * R) + [(0.0, None)] * (nVars - 2 * R)
    res = opt.linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, options=linProgOpts)
    if not res.success:
        sys.stderr.write("Region optimization failed\n")
        return None
    return [(res.x[i], res.x[R + i]) for i in range(R)]


def optimizeRegions(options, net, regions, regionLayouts, nodeCoords, edgeShapes):
    """Optimize split region angles and center positions with a linear program."""
    regData = []
    for name, _allEdges, _edges, mainLine, regNodeCoords, regEdgeShapes in regionLayouts:
        origCenter = mainLine[0]
        origAngle = gh.angleTo2D(mainLine[0], mainLine[1])
        newAngle = roundRegionAngle(origAngle, options)
        rotNC = {nid: gh.rotateAround2D(coord, newAngle, (0, 0)) for nid, coord in regNodeCoords.items()}
        rotES = {eid: [gh.rotateAround2D(p, newAngle, (0, 0)) for p in sh] for eid, sh in regEdgeShapes.items()}
        pts = list(rotNC.values()) + [p for sh in rotES.values() for p in sh]
        if not pts:
            continue
        rxMin = min(p[0] for p in pts)
        rxMax = max(p[0] for p in pts)
        ryMin = min(p[1] for p in pts)
        ryMax = max(p[1] for p in pts)
        rotMid = ((rxMin + rxMax) / 2.0, (ryMin + ryMax) / 2.0)
        regData.append({
            "name": name,
            "origCenter": origCenter,
            "origAngle": origAngle,
            "newAngle": newAngle,
            "axis": canonicalAxis(newAngle),
            "rotNC": rotNC,
            "rotES": rotES,
            "pts": pts,
            "rotMid": rotMid,
        })

    R = len(regData)
    centers = None
    if R > 1:
        adjShared = findRegionAdjacencies(net, regions, regData)
        adjPairs = sorted(adjShared.keys())
        alignedMap = selectAlignedRegionPairs(regData, adjPairs)
        started = time.time()
        if options.verbose:
            print("Optimizing layout of %s regions (%s adjacencies)" % (R, len(adjPairs)))
        extraSep = []
        for _ in range(REGION_OVERLAP_MAX_ITERS):
            centers = solveRegionPositions(options, regData, adjShared, alignedMap, extraSep)
            if centers is None:
                break
            added = False
            for i in range(R):
                for j in range(i + 1, R):
                    if (i, j) in adjShared or (i, j) in extraSep:
                        continue
                    di, dj = regData[i], regData[j]
                    d = nonAdjacentSepDirection(di, dj)
                    axes = [
                        (1.0, 0.0), (0.0, 1.0), d,
                        (math.cos(di["axis"]), math.sin(di["axis"])),
                        (-math.sin(di["axis"]), math.cos(di["axis"])),
                        (math.cos(dj["axis"]), math.sin(dj["axis"])),
                        (-math.sin(dj["axis"]), math.cos(dj["axis"])),
                    ]
                    if not regionsSeparated(di["pts"], centers[i], di["rotMid"],
                                            dj["pts"], centers[j], dj["rotMid"],
                                            axes, options.regionSpacing * 0.5):
                        extraSep.append((i, j))
                        added = True
            if not added:
                break
        if centers is not None and options.verbose:
            runtime = time.time() - started
            print("Region optimization succeeded after %ss" % runtime)

    nodePosList = defaultdict(list)
    for i, data in enumerate(regData):
        if centers is not None:
            shift = (centers[i][0] - data["rotMid"][0], centers[i][1] - data["rotMid"][1])
        elif R > 1 or not options.horizontal:
            shift = data["origCenter"]
        else:
            shift = (0.0, 0.0)
        for nid, p in data["rotNC"].items():
            nodePosList[nid].append((p[0] + shift[0], p[1] + shift[1]))
        for eid, sh in data["rotES"].items():
            edgeShapes[eid] = [(p[0] + shift[0], p[1] + shift[1]) for p in sh]

    for nid, plist in nodePosList.items():
        nodeCoords[nid] = (
            sum(p[0] for p in plist) / len(plist),
            sum(p[1] for p in plist) / len(plist),
        )


def cleanShapes(options, net, nodeCoords, edgeShapes, stops):
    """Ensure consistent edge shape in case the same edge was part of multiple regions"""

    for edgeID, shape in edgeShapes.items():
        edge = net.getEdge(edgeID)
        fromID = edge.getFromNode().getID()
        toID = edge.getToNode().getID()
        if options.optimizeRegions:
            bidiID = edge.getBidi().getID() if edge.getBidi() else None
            isStop = edgeID in stops or bidiID in stops
            if (shape[0] != nodeCoords[fromID] or shape[-1] != nodeCoords[toID]) and isStop and len(shape) == 2:
                if shape[0] != nodeCoords[fromID]:
                    shape.insert(0, shape[0])
                if shape[-1] != nodeCoords[toID]:
                    shape.append(shape[-1])
        elif ((shape[0] != nodeCoords[fromID] or shape[-1] != nodeCoords[toID])
                and options.horizontal and edgeID in stops and len(shape) == 2):
            shape.insert(0, shape[0])
            shape.append(shape[-1])
        shape[0] = nodeCoords[fromID]
        shape[-1] = nodeCoords[toID]


def shapeStr(shape):
    return ' '.join(["%.2f,%.2f" % coord for coord in shape])


def splitNet(options):
    # 1. create region file from stops
    options.regionfile = options.prefix + ".taz.xml"
    splitfile = options.prefix + ".split.edg.xml"
    oldNet = options.netfile
    oldStops = options.stopfile

    if options.verbose:
        print("Creating region file '%s'" % options.regionfile)
    subprocess.call([sys.executable, STATION_DISTRICTS,
                     '-n', options.netfile,
                     '-s', options.stopfile,
                     '-o', options.regionfile,
                     '--split-output', splitfile])

    # 2. optionally split the network if regions have shared edges
    numSplits = len(list(sumolib.xml.parse(splitfile, 'edge')))
    if numSplits > 0:
        if options.verbose:
            print("Splitting %s edges to ensure distinct regions" % numSplits)

        # rebuilt the network and stop file
        if options.netfile[-11:] == ".net.xml.gz":
            options.netfile = options.netfile[:-11] + ".split.net.xml.gz"
        else:
            options.netfile = options.netfile[:-8] + ".split.net.xml"
        if options.stopfile[-8:] == ".add.xml":
            options.stopfile = options.stopfile[:-8] + ".split.add.xml"
        else:
            options.stopfile = options.stopfile[:-4] + ".split.xml"

        subprocess.call([NETCONVERT,
                         '-e', splitfile,
                         '-s', oldNet,
                         '-o', options.netfile,
                         '--ptstop-files', oldStops,
                         '--ptstop-output', options.stopfile])

        if options.verbose:
            print("Re-creating region file '%s' after splitting network" % options.regionfile)
        subprocess.call([sys.executable, STATION_DISTRICTS,
                         '-n', options.netfile,
                         '-s', options.stopfile,
                         '-o', options.regionfile])


def main(options):
    if options.split:
        splitNet(options)

    if options.verbose:
        print("Reading net")
    net = sumolib.net.readNet(options.netfile)
    stops = getStops(options.stopfile, net)

    regions = loadRegions(options, net)
    multiRegions = len(regions) > 1
    nodeCoords = dict()
    edgeShapes = dict()

    if options.optimizeRegions:
        regionLayouts = []
        for name, allEdges in regions.items():
            edges = filterBidi(allEdges)
            if not edges:
                continue
            if options.verbose:
                print("Processing region '%s' with %s edges" % (name, len(edges)))
            regNodeCoords = dict()
            regEdgeShapes = dict()
            initShapes(edges, regNodeCoords, regEdgeShapes)
            mainLine = findMainline(options, name, net, allEdges, stops)
            rotateByMainLine(mainLine, edges, regNodeCoords, regEdgeShapes, False)
            if not options.skipYOpt:
                nodeYValues = computeTrackOrdering(options, mainLine, edges, regNodeCoords, regEdgeShapes, name)
                if nodeYValues:
                    patchShapes(options, edges, regNodeCoords, regEdgeShapes, nodeYValues)
                    if options.trackLength:
                        patchXValues(options, edges, regNodeCoords, regEdgeShapes)
            regionLayouts.append((name, allEdges, edges, mainLine, regNodeCoords, regEdgeShapes))
        optimizeRegions(options, net, regions, regionLayouts, nodeCoords, edgeShapes)
    else:
        for name, allEdges in regions.items():
            edges = filterBidi(allEdges)
            if options.verbose:
                print("Processing region '%s' with %s edges" % (name, len(edges)))
            initShapes(edges, nodeCoords, edgeShapes)
            mainLine = findMainline(options, name, net, allEdges, stops)
            rotateByMainLine(mainLine, edges, nodeCoords, edgeShapes, False)
            if not options.skipYOpt:
                nodeYValues = computeTrackOrdering(options, mainLine, edges, nodeCoords, edgeShapes, name)
                if nodeYValues:
                    patchShapes(options, edges, nodeCoords, edgeShapes, nodeYValues)
                    if options.trackLength:
                        patchXValues(options, edges, nodeCoords, edgeShapes)
            rotateByMainLine(mainLine, edges, nodeCoords, edgeShapes, True, options.horizontal, multiRegions)

    if len(regions) > 1:
        cleanShapes(options, net, nodeCoords, edgeShapes, stops)

    with open(options.output_nodes, 'w') as outf_nod:
        sumolib.writeXMLHeader(outf_nod, "$Id$", "nodes", options=options)
        for nodeID in sorted(nodeCoords.keys()):
            coord = nodeCoords[nodeID]
            outf_nod.write('    <node id="%s" x="%.2f" y="%.2f"/>\n' % (
                nodeID, coord[0], coord[1]))
        outf_nod.write("</nodes>\n")

    with open(options.output_edges, 'w') as outf_edg:
        sumolib.writeXMLHeader(outf_edg, "$Id$", "edges", schemaPath="edgediff_file.xsd", options=options)
        for edgeID in sorted(edgeShapes.keys()):
            shape = edgeShapes[edgeID]
            edge = net.getEdge(edgeID)
            outf_edg.write('    <edge id="%s" shape="%s" length="%.2f"/>\n' % (
                edgeID, shapeStr(shape), edge.getLength()))
            if edge.getBidi():
                outf_edg.write('    <edge id="%s" shape="%s" length="%.2f"/>\n' % (
                    edge.getBidi().getID(), shapeStr(reversed(shape)), edge.getLength()))
        # remove the rest of the network
        if options.filterRegions and not options.keepAll:
            for edge in net.getEdges():
                if edge.getID() not in edgeShapes and edge.getBidi() not in edgeShapes:
                    outf_edg.write('    <delete id="%s"/>\n' % (edge.getID()))
        outf_edg.write("</edges>\n")

    if not options.skipBuilding:
        if options.verbose:
            print("Building new net")
        sys.stderr.flush()
        subprocess.call([NETCONVERT,
                         '-s', options.netfile,
                         '-n', options.output_nodes,
                         '-e', options.output_edges,
                         '-o', options.output_net,
                         ], stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main(get_options())
