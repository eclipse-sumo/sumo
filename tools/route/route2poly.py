#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2012-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    route2poly.py
# @author  Jakob Erdmann
# @author  Michael Behrisch
# @date    2012-11-15

"""
From a sumo network and a route file, this script generates a polygon (polyline) for every route
which can be loaded with sumo-gui for visualization
"""
from __future__ import absolute_import
import sys
import os
import itertools
import random
from collections import defaultdict
SUMO_HOME = os.environ.get('SUMO_HOME',
                           os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.append(os.path.join(SUMO_HOME, 'tools'))
from sumolib.output import parse  # noqa
from sumolib.net import readNet  # noqa
from sumolib.miscutils import Colorgen  # noqa
from sumolib import geomhelper  # noqa
from sumolib.options import ArgumentParser  # noqa


def parse_args(args):
    ap = ArgumentParser(description="generates a polygon for every loaded route")
    ap.add_option("net", category="input", type=ap.net_file,
                  help="input net file")
    ap.add_option("routefiles", nargs="+", category="input", type=ap.file_list,
                  help="input route files")
    ap.add_option("-o", "--outfile", category="output", type=ap.file,
                  help="name of output file")
    ap.add_option("-u", "--hue", default="random",
                  help="hue for polygons (float from [0,1] or 'random')")
    ap.add_option("-s", "--saturation", default=1,
                  help="saturation for polygons (float from [0,1] or 'random')")
    ap.add_option("-b", "--brightness", default=1,
                  help="brightness for polygons (float from [0,1] or 'random')")
    ap.add_option("-l", "--layer", default=100,
                  help="layer for generated polygons")
    ap.add_option("--geo", action="store_true", default=False,
                  help="write polygons with geo-coordinates")
    ap.add_option("--internal", action="store_true", default=False,
                  help="include internal edges in generated shapes")
    ap.add_option("--spread", type=float,
                  help="spread polygons laterally to avoid overlap")
    ap.add_option("--blur", type=float, default=0,
                  help="maximum random disturbance to route geometry")
    ap.add_option("--scale-width", type=float, dest="scaleWidth",
                  help=("group similar routes and scale width by group size or route probability," +
                        "multiplied with the given factor (in m)"))
    ap.add_option("--filter-count", type=float, dest="filterCount",
                  help="only include routes that occur at least INT times")
    ap.add_option("--standalone", action="store_true", default=False,
                  help="Parse stand-alone routes that are not define as child-element of a vehicle")
    ap.add_option("--filter-output.file", dest="filterOutputFile",
                  help="only write output for edges in the given selection file")
    ap.add_option("-t", "--taz-files", dest="tazfiles", category="input", type=ap.additional_file_list,
                  help="load TAZ definitions from FILE(s) for filtering")
    ap.add_option("--from-taz", dest="fromTaz", category="processing", type=str,
                  help="only include routes starting in one of the given comma-separated TAZ IDs")
    ap.add_option("--to-taz", dest="toTaz", category="processing", type=str,
                  help="only include routes ending in one of the given comma-separated TAZ IDs")
    ap.add_option("--seed", type=int, help="random seed")
    options = ap.parse_args(args=args)
    if options.seed:
        random.seed(options.seed)
    options.colorgen = Colorgen((options.hue, options.saturation, options.brightness))
    if options.outfile is None:
        options.outfile = options.routefiles[0] + ".poly.xml"

    return options


def randomize_pos(pos, blur):
    return tuple([val + random.uniform(-blur, blur) for val in pos])


MISSING_EDGES = set()
SPREAD = defaultdict(set)
SPREAD_MAX = [0]


def getSpread(lanes, positive=False):
    """find the smallest spread value that is available for all lanes"""
    cands = []
    if not positive:
        cands.append(0)
    for i in range(1, SPREAD_MAX[0] + 2):
        cands.append(i)
        if not positive:
            cands.append(-i)

    for i in cands:
        if all([i not in SPREAD[lane] for lane in lanes]):
            SPREAD_MAX[0] = max(SPREAD_MAX[0], i)
            for lane in lanes:
                SPREAD[lane].add(i)
            return i
        else:
            pass
            # print(i, [l.getID() for l in lanes])
    assert False


def hasBidi(lanes):
    for lane in lanes:
        if lane.getEdge().getBidi():
            return True
    return False


def generate_poly(options, net, id, color, edges, outf, type="route", lineWidth=None, params=None):
    if params is None:
        params = {}
    lanes = []
    spread = 0
    for e in edges:
        if net.hasEdge(e):
            lanes.append(net.getEdge(e).getLane(0))
        else:
            if e not in MISSING_EDGES:
                sys.stderr.write("Warning: unknown edge '%s'\n" % e)
                MISSING_EDGES.add(e)
    if not lanes:
        return
    if options.internal and len(lanes) > 1:
        lanes2 = []
        preferedCon = -1
        for i, lane in enumerate(lanes):
            edge = lane.getEdge()
            if i == 0:
                cons = edge.getConnections(lanes[i + 1].getEdge())
                if cons:
                    lanes2.append(cons[preferedCon].getFromLane())
                else:
                    lanes2.append(lane)
            else:
                cons = lanes[i - 1].getEdge().getConnections(edge)
                if cons:
                    viaID = cons[preferedCon].getViaLaneID()
                    if viaID:
                        via = net.getLane(viaID)
                        lanes2.append(via)
                        cons2 = via.getEdge().getConnections(edge)
                        if cons2:
                            viaID2 = cons2[preferedCon].getViaLaneID()
                            if viaID2:
                                via2 = net.getLane(viaID2)
                                lanes2.append(via2)
                        lanes2.append(cons[preferedCon].getToLane())
                else:
                    lanes2.append(lane)
        lanes = lanes2

    shape = list(itertools.chain(*list(lane.getShape() for lane in lanes)))
    if options.spread:
        spread = getSpread(lanes, hasBidi(lanes))
        if spread:
            shape = geomhelper.move2side(shape, options.spread * spread)
            params["spread"] = str(spread)
    if options.blur > 0:
        shape = [randomize_pos(pos, options.blur) for pos in shape]

    geoFlag = ""
    lineWidth = '' if lineWidth is None else ' lineWidth="%s"' % lineWidth
    if options.geo:
        shape = [net.convertXY2LonLat(*pos) for pos in shape]
        geoFlag = ' geo="true"'
    shapeString = ' '.join('%s,%s' % (x, y) for x, y in shape)
    close = '/'
    if params:
        close = ''
    outf.write('<poly id="%s" color="%s" layer="%s" type="%s" shape="%s"%s%s%s>\n' % (
        id, color, options.layer, type, shapeString, geoFlag, lineWidth, close))
    if params:
        for key, value in params.items():
            outf.write('    <param key="%s" value="%s"/>\n' % (key, value))
        outf.write('</poly>\n')


def filterEdges(edges, keep):
    if keep is None:
        return edges
    else:
        return [e for e in edges if e in keep]


def loadTazEdges(tazfiles):
    sources = defaultdict(set)
    sinks = defaultdict(set)
    if not tazfiles:
        return sources, sinks
    files = tazfiles.split(',') if isinstance(tazfiles, str) else tazfiles
    for tf in files:
        for taz in parse(tf, 'taz'):
            if taz.edges:
                edges = taz.edges.split()
                sources[taz.id].update(edges)
                sinks[taz.id].update(edges)
            if taz.tazSource:
                sources[taz.id].update([s.id for s in taz.tazSource])
            if taz.tazSink:
                sinks[taz.id].update([s.id for s in taz.tazSink])
    return sources, sinks


def parseRoutes(options):
    known_ids = set()

    def unique_id(cand, index=0):
        cand2 = cand
        if index > 0:
            cand2 = "%s#%s" % (cand, index)
        if cand2 in known_ids:
            return unique_id(cand, index + 1)
        else:
            known_ids.add(cand2)
            return cand2

    keep = None
    if options.filterOutputFile is not None:
        keep = set()
        with open(options.filterOutputFile) as filterOutput:
            for line in filterOutput:
                if line.startswith('edge:'):
                    keep.add(line.replace('edge:', '').strip())

    from_taz_set = set(options.fromTaz.split(',')) if options.fromTaz else None
    to_taz_set = set(options.toTaz.split(',')) if options.toTaz else None
    taz_sources, taz_sinks = loadTazEdges(options.tazfiles)
    allowed_src_edges = set()
    allowed_dst_edges = set()
    if from_taz_set and options.tazfiles:
        for tid in from_taz_set:
            allowed_src_edges.update(taz_sources.get(tid, ()))
    if to_taz_set and options.tazfiles:
        for tid in to_taz_set:
            allowed_dst_edges.update(taz_sinks.get(tid, ()))

    def matches_taz(raw_edges, veh_from_taz=None, veh_to_taz=None):
        if not raw_edges:
            return False
        if from_taz_set is not None:
            ok_from = (veh_from_taz in from_taz_set if veh_from_taz is not None
                       else raw_edges[0] in allowed_src_edges)
            if not ok_from:
                return False
        if to_taz_set is not None:
            ok_to = (veh_to_taz in to_taz_set if veh_to_taz is not None
                     else raw_edges[-1] in allowed_dst_edges)
            if not ok_to:
                return False
        return True

    for routefile in options.routefiles:
        print("parsing %s" % routefile)
        if options.standalone:
            for route in parse(routefile, 'route'):
                raw_edges = route.edges.split()
                if matches_taz(raw_edges):
                    yield unique_id(route.id), filterEdges(raw_edges, keep), route.probability
        else:
            for vehicle in parse(routefile, 'vehicle'):
                veh_from = vehicle.fromTaz
                veh_to = vehicle.toTaz
                if vehicle.routeDistribution:
                    for route in vehicle.routeDistribution[0].route:
                        raw_edges = route.edges.split()
                        if matches_taz(raw_edges, veh_from, veh_to):
                            yield unique_id(vehicle.id), filterEdges(raw_edges, keep), None
                elif vehicle.route:
                    raw_edges = vehicle.route[0].edges.split()
                    if matches_taz(raw_edges, veh_from, veh_to):
                        yield unique_id(vehicle.id), filterEdges(raw_edges, keep), None


def main(args):
    options = parse_args(args)
    net = readNet(options.net, withInternal=options.internal)

    with open(options.outfile, 'w') as outf:
        outf.write('<polygons>\n')
        if options.scaleWidth is None:
            for route_id, edges, _ in parseRoutes(options):
                generate_poly(options, net, route_id, options.colorgen(), edges, outf)
        else:
            count = {}
            for route_id, edges, rCount in parseRoutes(options):
                edges = tuple(edges)
                rCount = 1 if rCount is None else float(rCount)
                if edges in count:
                    count[edges][0] += rCount
                else:
                    count[edges] = [rCount, route_id]

            countItems = [(-n, route_id, edges) for edges, (n, route_id) in count.items()]
            for nNeg, route_id, edges in sorted(countItems):
                n = -nNeg
                if options.filterCount and n < options.filterCount:
                    continue
                width = options.scaleWidth * n
                params = {'count': str(n)}
                generate_poly(options, net, route_id, options.colorgen(), edges, outf, lineWidth=width, params=params)

        outf.write('</polygons>\n')


if __name__ == "__main__":
    main(sys.argv[1:])
