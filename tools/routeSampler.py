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

# @file    routeSampler.py
# @author  Jakob Erdmann
# @date    2020-02-07

"""
Samples routes from a given set to fulfill specified counting data (edge counts or turn counts)
"""

from __future__ import absolute_import
from __future__ import print_function

import os
import sys
from collections import defaultdict
from math import ceil, isfinite, modf
# multiprocessing imports
import multiprocessing
import numpy as np

try:
    from StringIO import StringIO
except ImportError:
    from io import StringIO

if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa
from sumolib.miscutils import parseTime, humanReadableTime, Benchmarker, getFlowNumber, openz  # noqa
from sumolib.net.lane import is_vehicle_class  # noqa
from sumolib.statistics import setPrecision  # noqa

PRESERVE_INPUT_COUNT = 'input'


def get_options(args=None):
    op = sumolib.options.ArgumentParser(description="Sample routes to match counts")
    # input
    op.add_argument("-r", "--route-files", category="input", dest="routeFiles", type=op.route_file_list,
                    help="Input route file", required=True)
    op.add_argument("-n", "--net-file", category="input", dest="netFile", type=op.net_file,
                    help="Input network file (for network-based flow and turnaround constraints)")
    op.add_argument("-t", "--turn-files", category="input", dest="turnFiles", type=op.file_list,
                    help="Input turn-count file")
    op.add_argument("-T", "--turn-ratio-files", category="input", dest="turnRatioFiles", type=op.file_list,
                    help="Input turn-ratio file")
    op.add_argument("-d", "--edgedata-files", category="input", dest="edgeDataFiles", type=op.file_list,
                    help="Input edgeData file (for counts)")
    op.add_argument("-O", "--od-files", category="input", dest="odFiles", type=op.file_list,
                    help="Input edgeRelation and tazRelation files for origin-destination counts")
    op.add_argument("--taz-files", category="input", dest="tazFiles", type=op.file_list,
                    help="Input TAZ (district) definitions for interpreting tazRelation files")
    op.add_argument("--edgedata-attribute", category="input", dest="edgeDataAttr", default="entered",
                    help="Read edgeData counts from the given attribute")
    op.add_argument("--arrival-attribute", category="input", dest="arrivalAttr",
                    help="Read arrival counts from the given edgeData file attribute")
    op.add_argument("--depart-attribute", category="input", dest="departAttr",
                    help="Read departure counts from the given edgeData file attribute")
    op.add_argument("--turn-attribute", category="input", dest="turnAttr", default="count",
                    help="Read turning counts and origin-destination counts from the given attribute")
    op.add_argument("--turn-ratio-attribute", category="input", dest="turnRatioAttr", default="probability",
                    help="Read turning ratios from the given attribute")
    # output
    op.add_argument("-o", "--output-file", category="output", dest="out", default="out.rou.xml", type=op.route_file,
                    help="Output route file")
    op.add_argument("--mismatch-output", category="output", dest="mismatchOut",
                    help="write cout-data with overflow/underflow information to FILE")
    op.add_argument("--precision", category="output", type=int, dest="precision", default=2,
                    help="Number of decimal digits in output")
    op.add_argument("--keep-stops", category="output", dest="keepStops", action="store_true", default=False,
                    help="Preserve stops from the input routes")
    op.add_argument("-v", "--verbose", category="output", action="store_true", default=False,
                    help="tell me what you are doing")
    op.add_argument("-V", "--verbose.histograms", category="output", dest="verboseHistogram", action="store_true",
                    default=False, help="print histograms of edge numbers and detector passing count")
    op.add_argument("--verbose.timing", category="output", dest="verboseTiming", action="store_true",
                    default=False, help="print time performance information")
    # attributes
    op.add_argument("--prefix", category="attributes", dest="prefix", default="",
                    help="prefix for the vehicle ids")
    op.add_argument("-a", "--attributes", category="attributes", dest="vehattrs", default="",
                    help="additional vehicle attributes")
    op.add_argument("-f", "--write-flows", category="attributes", dest="writeFlows",
                    help="write flows with the give style instead of vehicles [number|probability|poisson]")
    op.add_argument("-I", "--write-route-ids", category="attributes", dest="writeRouteIDs", action="store_true",
                    default=False, help="write routes with ids")
    op.add_argument("-u", "--write-route-distribution", category="attributes", dest="writeRouteDist",
                    help="write routeDistribution with the given ID instead of individual routes")
    op.add_argument("--pedestrians", category="attributes", action="store_true", default=False,
                    help="write person walks instead of vehicle routes")
    # time
    op.add_argument("-b", "--begin", category="time",
                    help="custom begin time (seconds or H:M:S)")
    op.add_argument("-e", "--end", category="time",
                    help="custom end time (seconds or H:M:S)")
    op.add_argument("-i", "--interval", category="time",
                    help="custom aggregation interval (seconds or H:M:S)")
    op.add_argument("--depart-distribution", category="time", dest="departDistVals",
                    help="load list of densities that cover [begin, end] to customize departure time probabilities")
    op.add_argument("--timeline", category="time",
                    help="load shares of intervals when splitting")
    # processing
    op.add_argument("--turn-max-gap", type=int, dest="turnMaxGap", default=0,
                    help="Allow at most a gap of INT edges between from-edge and to-edge")
    op.add_argument("--total-count", dest="totalCount",
                    help="Set a total count that should be reached (either as single value that is split " +
                    " proportionally among all intervals or as a list of counts per interval)." +
                    " Setting the value 'input' preserves input vehicle counts in each interval.")
    op.add_argument("--extra-od", dest="extraOD", action="store_true", default=False,
                    help="Permit traffic between OD-pairs that did not occur in the input")
    op.add_argument("-s", "--seed", type=int, default=42,
                    help="random seed")
    op.add_argument("--weighted", dest="weighted", action="store_true", default=False,
                    help="Sample routes according to their probability (or count)")
    op.add_argument("--optimize",
                    help="set optimization method level (full, INT boundary)")
    op.add_argument("--optimize-input", dest="optimizeInput", action="store_true", default=False,
                    help="Skip resampling and run optimize directly on the input routes")
    op.add_argument("--keep-attributes", dest="keepAttrs", action="store_true", default=False,
                    help="use loaded vehicle attributes when writing used routes")
    op.add_argument("--init-input", dest="initInput", action="store_true", default=False,
                    help="use loaded routes as initialization for the used routes")
    op.add_argument("--init-input.remove-overflow", dest="initInputRemove", action="store_true", default=False,
                    help="use loaded routes as initialization but remove those that are responsible for overflow")
    op.add_argument("--no-sampling", dest="noSampling", action="store_true", default=False,
                    help="Skip sampling of routes")
    op.add_argument("--min-count", dest="minCount", type=int, default=1,
                    help="Set minimum number of counting locations that a route must visit")
    op.add_argument("--minimize-vehicles", dest="minimizeVehs", type=float, default=0,
                    help="Set optimization factor from [0, 1[ for reducing the number of vehicles" +
                    "(prefer routes that pass multiple counting locations over routes that pass fewer)")
    op.add_argument("--geh-ok", dest="gehOk", type=float, default=5,
                    help="threshold for acceptable GEH values")
    op.add_argument("--geh-scale", dest="gehScale", type=float, default=None,
                    help="Should be set to 0.1 when loading traffic for a full day "
                         "(estimating peak hour traffic as 1/10 of daily traffic)")
    op.add_argument("--turn-ratio-total", dest="turnRatioTotal", type=float, default=1,
                    help="Set value for normalizing turning ratios (default 1)")
    op.add_argument("--turn-ratio-tolerance", dest="turnRatioTolerance", type=float,
                    help="Set tolerance for error in resulting ratios (relative to turn-ratio-total)")
    op.add_argument("--turn-ratio-abs-tolerance", dest="turnRatioAbsTolerance", type=int,
                    default=1, help="Set tolerance for error in resulting turning ratios as absolute count")
    op.add_argument("--threads", dest="threads", type=int, default=1,
                    help="If parallelization is desired, enter the number of CPUs to use. Set to a value >> then " +
                    "your machines CPUs if you want to utilize all CPUs (Default is 1)")
    op.add_argument("--merge-strategy", default="sum", choices=["sum", "ignore"],
                    help="how to merge different data points for the same location and interval")
    op.add_argument("-M", "--max-flow", category="processing", type=float, dest="maxFlow",
                    help="limit the number of vehicles per lane and hour to this value")
    op.add_argument("--max-flow-types", category="processing", dest="maxFlowTypes",
                    help="limit the number of vehicles per lane and hour by edge type "
                    "(comma-separated 'TYPE:FLOAT' pairs or FILE with 'TYPE FLOAT' per line)")
    op.add_argument("--max-turn-flow", category="processing", type=float, dest="maxTurnFlow",
                    help="limit the number of vehicles per turn-around connection and hour to this value")
    op.add_argument("--max-turn-ratio", category="processing", type=float, dest="maxTurnRatio",
                    help="limit the ratio of turn-arounds in relation to all movements from the same edge [0, 1]")
    op.add_argument("--vclass", category="processing", dest="vclass",
                    help="only consider lanes and connections that allow the given vehicle class "
                    "(default 'passenger', or 'pedestrian' with --pedestrians, or 'ignoring' for all)")

    options = op.parse_args(args=args)
    options.hasNetConstraints = any(v is not None for v in (
        options.maxFlow, options.maxFlowTypes, options.maxTurnFlow, options.maxTurnRatio))
    hasCountFiles = any((options.turnFiles, options.turnRatioFiles, options.edgeDataFiles, options.odFiles))
    if options.routeFiles is None or (not hasCountFiles and not (options.hasNetConstraints and options.totalCount)):
        sys.stderr.write("At least one file with counting data must be loaded\n")
        sys.exit()
    if options.hasNetConstraints and options.netFile is None:
        print("Error: Options --max-flow, --max-flow-types, --max-turn-flow, and --max-turn-ratio require --net-file",
              file=sys.stderr)
        sys.exit(1)
    if not hasCountFiles and (options.begin is None or options.end is None):
        print("Error: Options --begin and --end are required when using constraints without counting files",
              file=sys.stderr)
        sys.exit(1)
    if options.maxFlow is not None and (not isfinite(options.maxFlow) or options.maxFlow < 0):
        print("Error: --max-flow must be non-negative", file=sys.stderr)
        sys.exit(1)
    if options.maxTurnFlow is not None and (not isfinite(options.maxTurnFlow) or options.maxTurnFlow < 0):
        print("Error: --max-turn-flow must be non-negative", file=sys.stderr)
        sys.exit(1)
    if options.maxTurnRatio is not None and (not isfinite(options.maxTurnRatio) or not 0 <= options.maxTurnRatio <= 1):
        print("Error: --max-turn-ratio must be in [0, 1]", file=sys.stderr)
        sys.exit(1)
    if options.vclass is not None and options.vclass != "ignoring" and not is_vehicle_class(options.vclass):
        print("Error: Invalid vehicle class '%s'" % options.vclass, file=sys.stderr)
        sys.exit(1)
    options.typeMaxFlows = parseMaxFlowTypes(options.maxFlowTypes) if options.maxFlowTypes is not None else {}
    if options.writeRouteIDs and options.writeRouteDist:
        sys.stderr.write("Only one of the options --write-route-ids and --write-route-distribution may be used\n")
        sys.exit()
    if options.writeFlows not in [None, "number", "probability", "poisson"]:
        sys.stderr.write("Options --write-flows only accepts arguments 'number', 'probability' and 'poisson'\n")
        sys.exit()

    for attr in ["edgeDataAttr", "arrivalAttr", "departAttr", "turnAttr", "turnRatioAttr"]:
        if getattr(options, attr) not in [None, "None"]:
            setattr(options, attr, getattr(options, attr).split(","))

    options.routeFiles = options.routeFiles.split(',')
    options.turnFiles = options.turnFiles.split(',') if options.turnFiles is not None else []
    options.turnRatioFiles = options.turnRatioFiles.split(',') if options.turnRatioFiles is not None else []
    options.edgeDataFiles = options.edgeDataFiles.split(',') if options.edgeDataFiles is not None else []
    options.odFiles = options.odFiles.split(',') if options.odFiles is not None else []
    options.tazFiles = options.tazFiles.split(',') if options.tazFiles is not None else []
    if options.vehattrs and options.vehattrs[0] != ' ':
        options.vehattrs = ' ' + options.vehattrs

    if options.optimize is not None:
        try:
            import scipy.optimize  # noqa
            if options.optimize != "full":
                try:
                    options.optimize = int(options.optimize)
                except Exception:
                    print("Option optimize requires the value 'full' or an integer", file=sys.stderr)
                    sys.exit(1)
        except ImportError:
            print("Cannot use optimization (scipy not installed)", file=sys.stderr)
            sys.exit(1)

    if options.optimizeInput:
        if not isinstance(options.optimize, int):
            print("Option --optimize-input requires an integer argument for --optimize", file=sys.stderr)
            sys.exit(1)
        options.initInput = True
        options.noSampling = True

    if options.initInputRemove:
        options.initInput = True

    if options.threads > 1 and sys.version_info[0] < 3:
        print("Using multiple cpus is only supported for python 3", file=sys.stderr)
        sys.exit(1)

    if options.totalCount:
        if options.totalCount != PRESERVE_INPUT_COUNT:
            options.totalCount = list(map(int, options.totalCount.split(',')))

    if options.departDistVals:
        sep = ',' if ',' in options.departDistVals else None
        options.departDistVals = list(map(float, options.departDistVals.split(sep)))

    if options.timeline:
        TIME_LINES = {  # see https://sumo.dlr.de/docs/Demand/Importing_O/D_Matrices.html
            "TGw3_PKW":
            "0.9,0.5,0.2,0.2,0.5,1.3,7.0,9.3,6.7,4.2,4.0,3.8,4.1,4.6,5.0,6.7,9.6,9.2,7.1,4.8,3.5,2.7,2.2,1.9",  # noqa
            "TGw2_PKW":	"0.8,0.5,0.4,0.3,0.4,1.2,4.5,7.4,6.6,5.2,5.0,5.0,5.2,5.3,5.6,6.7,8.4,8.6,7.4,5.0,3.9,3.0,2.1,1.6",  # noqa
            "TGs1_PKW": "3.3,2.8,2.0,1.5,1.2,1.3,1.2,1.5,2.5,3.7,4.8,5.5,6.0,6.7,7.0,7.1,6.9,7.4,7.0,6.0,4.7,4.1,3.5,2.3",  # noqa
            "TGw_LKW": "0.3,0.4,0.4,0.6,0.8,2.0,4.8,7.5,9.0,8.7,9.0,9.0,7.5,8.4,7.8,6.9,5.4,4.0,2.7,1.8,1.2,0.9,0.6,0.3",  # noqa
            "TGs_LKW": "1.3,1.1,0.6,0.8,0.9,1.5,2.6,3.1,3.5,3.8,4.5,4.9,5.0,5.3,5.6,5.7,5.9,6.0,5.7,5.3,4.8,4.6,10.0,7.6"  # noqa
        }
        options.timeline = TIME_LINES.get(options.timeline, options.timeline)
        sep = ',' if ',' in options.timeline else None
        options.timeline = list(map(float, options.timeline.split(sep)))

    return options


def parseMaxFlowTypes(spec):
    result = {}
    if os.path.isfile(spec):
        with openz(spec) as f:
            for lineno, line in enumerate(f, 1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.rsplit(":", 1) if ":" in line and len(line.split()) == 1 else line.split()
                if len(parts) != 2:
                    print("Error: Invalid --max-flow-types entry '%s' in '%s' line %s" % (
                        line, spec, lineno), file=sys.stderr)
                    sys.exit(1)
                typeID, valStr = parts
                try:
                    val = float(valStr)
                except ValueError:
                    print("Error: Invalid flow value '%s' for edge type '%s'" % (valStr, typeID), file=sys.stderr)
                    sys.exit(1)
                if not isfinite(val) or val < 0:
                    print("Error: Maximum flow for edge type '%s' must be non-negative" % typeID, file=sys.stderr)
                    sys.exit(1)
                result[typeID] = val
    else:
        for entry in spec.split(","):
            entry = entry.strip()
            if not entry:
                continue
            if ":" not in entry:
                print("Error: Invalid --max-flow-types entry '%s' (expected 'TYPE:FLOAT' or FILE)" % entry,
                      file=sys.stderr)
                sys.exit(1)
            typeID, valStr = entry.rsplit(":", 1)
            try:
                val = float(valStr)
            except ValueError:
                print("Error: Invalid flow value '%s' for edge type '%s'" % (valStr, typeID), file=sys.stderr)
                sys.exit(1)
            if not isfinite(val) or val < 0:
                print("Error: Maximum flow for edge type '%s' must be non-negative" % typeID, file=sys.stderr)
                sys.exit(1)
            result[typeID] = val
    return result


def initNetConstraints(options):
    vclass = options.vclass or ("pedestrian" if options.pedestrians else "passenger")
    net = sumolib.net.readNet(options.netFile)
    edgeHourlyMaxFlow = {}
    turnaroundPairs = set()
    allowedTurnaroundPairs = set()
    for edge in net.getEdges():
        edgeID = edge.getID()
        routingType = edge.getRoutingType()
        edgeType = edge.getType()
        maxPerLane = None
        if routingType in options.typeMaxFlows:
            maxPerLane = options.typeMaxFlows[routingType]
        elif edgeType in options.typeMaxFlows:
            maxPerLane = options.typeMaxFlows[edgeType]
        elif options.maxFlow is not None:
            maxPerLane = options.maxFlow
        if maxPerLane is not None:
            numLanes = (edge.getLaneNumber() if vclass == "ignoring"
                        else sum(1 for lane in edge.getLanes() if lane.allows(vclass)))
            edgeHourlyMaxFlow[edgeID] = maxPerLane * numLanes
        if options.maxTurnFlow is not None or options.maxTurnRatio is not None:
            for toEdge, conns in edge.getOutgoing().items():
                turnConns = [c for c in conns if c.getDirection() in ("t", "T")]
                if turnConns:
                    pair = (edgeID, toEdge.getID())
                    turnaroundPairs.add(pair)
                    if any(c.allows(vclass) for c in turnConns):
                        allowedTurnaroundPairs.add(pair)
    options.edgeHourlyMaxFlow = edgeHourlyMaxFlow
    options.turnaroundPairs = turnaroundPairs
    options.allowedTurnaroundPairs = allowedTurnaroundPairs


class Routes:
    def __init__(self, routefiles, keepStops, rng):
        self.rng = rng
        self.all = []
        self.departs = []
        self.edgeProbs = defaultdict(zero)
        self.edgeIDs = {}
        self.withProb = 0
        self.routeStops = defaultdict(list)  # list of list of stops for the given edges
        self.vehAttrs = []
        self.namedRoutes = {}  # id -> index in all
        self.namedRouteStops = {}  # id -> stops
        self.vTypes = []

        def addEntry(edges, attrs, depart, prob, stops):
            self.all.append(edges)
            self.vehAttrs.append(attrs)
            self.departs.append(depart)
            self.edgeProbs[edges] += prob
            if keepStops and stops:
                self.routeStops[edges].append(stops)

        for routefile in routefiles:
            warned = False
            # not all routes may have specified probability, in this case use their number of occurrences
            for tag in sumolib.xml.parse(routefile):
                edges = None
                stops = []
                attrs = None
                depart = None
                prob = 1
                if tag.name == 'route':
                    self.namedRoutes[tag.id] = len(self.all)
                    edges = tuple(tag.edges.split())
                    self.edgeIDs[edges] = tag.id
                    if tag.stop:
                        stops = list(tag.stop)
                        self.namedRouteStops[tag.id] = stops
                    if tag.hasAttribute("probability"):
                        self.withProb += 1
                        prob = float(tag.probability)
                    if prob <= 0:
                        print("Warning: probability must be positive for route '%s'" % tag.id, file=sys.stderr)
                        prob = 0
                elif tag.name == 'vehicle' or tag.name == 'flow':
                    attrs = tuple(tag.getAttributes())
                    if tag.hasAttribute('depart'):
                        try:
                            depart = parseTime(tag.depart)
                        except ValueError:
                            depart = None
                    elif tag.hasAttribute('begin'):
                        try:
                            depart = parseTime(tag.begin)
                        except ValueError:
                            depart = None
                    vehStops = list(tag.stop) if tag.stop else []
                    if tag.hasAttribute('route'):
                        edges = self.all[self.namedRoutes[tag.route]]
                        stops = list(self.namedRouteStops.get(tag.route, []))
                    elif tag.hasChild('route'):
                        edges = tuple(tag.route[0].edges.split())
                        if tag.route[0].stop:
                            stops = list(tag.route[0].stop)
                        if tag.route[0].hasAttribute("probability"):
                            self.withProb += 1
                            prob = float(tag.route[0].probability)
                        if prob <= 0:
                            print("Warning: probability must be positive for route in vehicle '%s'" % tag.id,
                                  file=sys.stderr)
                            prob = 0
                    elif tag.hasChild('routeDistribution') and tag.routeDistribution[0].hasChild('route'):
                        distRoutes = tag.routeDistribution[0].route
                        activeIdx = (int(tag.routeDistribution[0].last)
                                     if tag.routeDistribution[0].hasAttribute('last')
                                     else len(distRoutes) - 1)
                        for rIdx, route in enumerate(distRoutes):
                            rEdges = tuple(route.edges.split())
                            rStops = (list(route.stop) if route.stop else []) + vehStops
                            rProb = 1
                            if route.hasAttribute("probability"):
                                self.withProb += 1
                                rProb = float(route.probability)
                            if rProb <= 0:
                                print("Warning: probability must be positive for route in vehicle '%s'" % tag.id,
                                      file=sys.stderr)
                                rProb = 0
                            if rEdges:
                                addEntry(rEdges, attrs, depart if rIdx == activeIdx else None, rProb, rStops)
                        continue
                    else:
                        if not warned:
                            print("Warning: Ignoring %s in file '%s' because it does not contain edges." % (
                                tag.name, routefile), file=sys.stderr)
                            warned = True
                        continue
                    if vehStops:
                        stops += vehStops
                elif tag.name == 'person':
                    if tag.hasAttribute('depart'):
                        try:
                            depart = parseTime(tag.depart)
                        except ValueError:
                            depart = None
                    if tag.walk:
                        if tag.walk[0].edges is None:
                            if not warned:
                                print("Warning: Ignoring walk for person %s in file '%s' "
                                      "because it does not contain edges." % (tag.id, routefile), file=sys.stderr)
                                warned = True
                            continue
                        edges = tuple(tag.walk[0].edges.split())
                        if len(tag.walk) > 1:
                            if not warned:
                                print("Warning: Ignoring walks beyond the first for person %s in file '%s'." % (
                                    tag.id, routefile), file=sys.stderr)
                                warned = True
                elif tag.name == 'vType':
                    self.vTypes.append(tag)

                if edges:
                    addEntry(edges, attrs, depart, prob, stops)

        self.unique = sorted(list(self.edgeProbs.keys()))
        self.uniqueSets = [set(edges) for edges in self.unique]
        self.number = len(self.unique)
        self.edges2index = dict([(e, i) for i, e in enumerate(self.unique)])
        if len(self.unique) == 0:
            print("Error: no input routes loaded", file=sys.stderr)
            sys.exit()
        self.probabilities = np.array([self.edgeProbs[e] for e in self.unique], dtype=np.float64)
        self.unique2all = None
        self.edge2routes = None
        self.pair2routes = None
        self.from2to = None

    def ensureEdgeIndex(self):
        if self.edge2routes is not None:
            return
        self.edge2routes = defaultdict(set)
        self.pair2routes = defaultdict(set)
        self.from2to = defaultdict(set)
        for rIdx, edges in enumerate(self.unique):
            for e in self.uniqueSets[rIdx]:
                self.edge2routes[e].add(rIdx)
            for i in range(len(edges) - 1):
                u, v = edges[i], edges[i + 1]
                self.pair2routes[(u, v)].add(rIdx)
                self.from2to[u].add(v)

    def write(self, outf, prefix, intervalPrefix, routeIndex, count, writeDist=False):
        edges = self.unique[routeIndex]
        indent = ' ' * 8
        comment = []
        probability = ""
        ID = ' id="%s%s%s"' % (prefix, intervalPrefix, routeIndex) if prefix is not None else ""
        if ID:
            probability = ' probability="%s"' % count
            if not writeDist:
                indent = ' ' * 4
        if ID and edges in self.edgeIDs:
            comment.append("(%s)" % self.edgeIDs[edges])
        comment = ' '.join(comment)
        if comment:
            comment = " <!-- %s -->" % comment

        stops = []
        stopCandidates = self.routeStops.get(edges)
        if stopCandidates:
            stops = stopCandidates[self.rng.choice(range(len(stopCandidates)))]
        close = '' if stops else '/'
        outf.write('%s<route%s edges="%s"%s%s>%s\n' % (indent, ID, ' '.join(edges), probability, close, comment))
        if stops:
            for stop in stops:
                outf.write(stop.toXML(indent + ' ' * 4))
            outf.write('%s</route>\n' % indent)

    def sampleAttrs(self, rng, vehID, depart, uniqueIndex, begin=None, end=None, isLast=False):
        if self.unique2all is None:
            # init once
            nUnique = len(self.unique)
            self.usedIDs = set()
            self.unique2all = [set() for i in range(nUnique)]
            self.unique2allUsed = [set() for i in range(nUnique)]
            for i, edges in enumerate(self.all):
                i2 = self.edges2index[edges]
                self.unique2all[i2].add(i)
                self.unique2allUsed[i2].add(i)

        unused = self.unique2allUsed[uniqueIndex]
        if not unused:
            unused.update(self.unique2all[uniqueIndex])

        if begin is not None:
            intervalUnused = [idx for idx in unused if self.departs[idx] is not None
                              and begin <= self.departs[idx]
                              and (self.departs[idx] < end or (isLast and self.departs[idx] == end))]
            if intervalUnused:
                allIndex = rng.choice(tuple(intervalUnused))
            else:
                intervalAll = [idx for idx in self.unique2all[uniqueIndex] if self.departs[idx] is not None
                               and begin <= self.departs[idx]
                               and (self.departs[idx] < end or (isLast and self.departs[idx] == end))]
                allIndex = rng.choice(tuple(intervalAll)) if intervalAll else rng.choice(tuple(unused))
            unused.discard(allIndex)
        else:
            allIndex = rng.choice(tuple(unused))
            unused.remove(allIndex)
        result = []
        duplicate = False
        origDepart = depart
        attrs = self.vehAttrs[allIndex]
        if attrs is None:
            return vehID, depart, ''
        for a, v in attrs:
            if a == 'id':
                vehID = v
                i = 1
                while vehID in self.usedIDs:
                    duplicate = True
                    vehID = "%s#%s" % (v, i)
                    i += 1
                self.usedIDs.add(vehID)
            elif a == 'depart':
                origDepart = parseTime(v)
            else:
                result.append(' %s="%s"' % (a, v))
        if begin is not None and not (begin <= origDepart <= end):
            duplicate = True
        return vehID, depart if duplicate else origDepart, ' '.join(result)


class DepartDist:
    def __init__(self, vals, begin, end):
        self.begin = begin
        self.end = end
        # normalize vals
        s = sum(vals)
        vals = [v / s for v in vals]
        # prepare CDF
        binWidth = (end - begin) / len(vals)
        self.cdf_x = [begin + i * binWidth for i in range(len(vals) + 1)]
        self.cdf_y = [0]
        for v in vals:
            self.cdf_y.append(self.cdf_y[-1] + v)

    def sample(self, rng, n, begin, end):
        """sample n values between begin and end"""
        left, right = np.interp([begin, end], self.cdf_x, self.cdf_y)
        # construct inverse CDF truncated to left and right
        icdf_x = [left]
        icdf_y = [begin]
        for x, y in zip(self.cdf_y, self.cdf_x):
            if y > begin and y < end:
                icdf_x.append(x)
                icdf_y.append(y)
        icdf_x.append(right)
        icdf_y.append(end)

        # obtain n random variables between left and right
        scale = right - left
        r = [left + v * scale for v in rng.random(n)]

        # evaluate icdf
        return np.interp(r, icdf_x, icdf_y)


class CountData:
    def __init__(self, count, edgeTuple, allRoutes, isOrigin, isDest, isRatio, isTaz, options,
                 isMax=False, routeSet=None, turnRouteSet=None, otherRouteSet=None):
        self.index = None
        self.origCount = count
        self.count = count
        self.edgeTuple = edgeTuple
        self.isOrigin = isOrigin
        self.isDest = isDest
        self.isRatio = isRatio
        self.isTaz = isTaz
        self.isMax = isMax
        self.ratioSiblings = []
        self.assignedCount = 0
        self.turnCount = 0
        self.otherCount = 0
        self.turnRouteSet = set(turnRouteSet) if turnRouteSet is not None else set()
        self.otherRouteSet = set(otherRouteSet) if otherRouteSet is not None else set()
        self.options = options  # multiprocessing had issue with sumolib.options.getOptions().turnMaxGap
        if routeSet is not None:
            self.routeSet = set(routeSet)
        else:
            self.routeSet = set()
            for routeIndex, edges in enumerate(allRoutes.unique):
                if self.routePasses(edges, allRoutes.uniqueSets[routeIndex]) is not None:
                    self.routeSet.add(routeIndex)

    def routePasses(self, edges, edgeSet):
        if self.isTaz:
            if (inTaz(self.options, edges[0], self.edgeTuple[0], True) and
                    inTaz(self.options, edges[-1], self.edgeTuple[-1], False)):
                return 0
            else:
                return None
        if self.isOrigin or self.isDest:
            passes = ((not self.isOrigin or edges[0] == self.edgeTuple[0]) and
                      (not self.isDest or edges[-1] == self.edgeTuple[-1]))
            if not passes:
                return None
            else:
                return 0 if self.isOrigin else len(edges) - 1
        firstEdge = self.edgeTuple[0]
        if firstEdge in edgeSet:
            i = edges.index(firstEdge)
            maxDelta = self.options.turnMaxGap + 1
            for edge in self.edgeTuple[1:]:
                if edge in edgeSet:
                    try:
                        i2 = edges.index(edge, i)
                        if i2 - i > maxDelta:
                            return None
                        i = i2
                    except ValueError:
                        # other edge came earlier in route
                        return None
                else:
                    # other edge not in route
                    return None
        else:
            # first edge not in route
            return None
        return i

    def use(self, n=1, routeIndex=None):
        if self.isMax and self.isRatio:
            if routeIndex in self.turnRouteSet:
                self.turnCount += n
                self.assignedCount += n
            if routeIndex in self.otherRouteSet:
                self.otherCount += n
        else:
            self.count -= n
            self.assignedCount += n

    def canUse(self, routeIndex, remove=False):
        if self.isMax and self.isRatio:
            if remove:
                if routeIndex not in self.otherRouteSet or routeIndex in self.turnRouteSet:
                    return True
                return (1.0 - self.origCount) * self.turnCount <= self.origCount * (self.otherCount - 1) + 1e-9
            if routeIndex not in self.turnRouteSet:
                return True
            do = 1 if routeIndex in self.otherRouteSet else 0
            return (1.0 - self.origCount) * (self.turnCount + 1) <= self.origCount * (self.otherCount + do) + 1e-9
        if self.isMax and remove:
            return True
        return self.count > 0

    def canAddTurn(self):
        return (1.0 - self.origCount) * (self.turnCount + 1) <= self.origCount * self.otherCount + 1e-9

    def addCount(self, count):
        self.count += count
        self.origCount += count

    def updateTurnRatioCounts(self, openRoutes, openCounts, updateSiblings=False):
        if self.isRatio:
            total = self.getSiblingCount()
            permitted = total * self.origCount + self.options.turnRatioAbsTolerance
            if permitted > self.assignedCount:
                self.count = permitted - self.assignedCount
                for rI in self.routeSet:
                    if rI not in openRoutes:
                        openRoutes.append(rI)
                if self.index not in openCounts:
                    openCounts.append(self.index)
            if updateSiblings:
                for cd2 in self.ratioSiblings:
                    if cd2 != self:
                        cd2.updateTurnRatioCounts(openRoutes, openCounts)

    def getSiblingCount(self):
        if not self.isRatio:
            return None
        return sum([cd2.assignedCount for cd2 in self.ratioSiblings])

    def assignedProbability(self):
        if not self.isRatio:
            return None
        sibCount = self.getSiblingCount()
        return 0 if sibCount == 0 else self.assignedCount / sibCount

    def __repr__(self):
        return "CountData(edges=%s, count=%s, origCount=%s%s%s%s%s)\n" % (
            self.edgeTuple, self.count, self.origCount,
            ", isOrigin=True" if self.isOrigin else "",
            ", isDest=True" if self.isDest else "",
            ", isRatio=True" if self.isRatio else "",
            (", sibs=%s" % len(self.ratioSiblings)) if self.isRatio else "")


def _run_func(args):
    func, interval, kwargs, num = args
    kwargs["cpuIndex"] = num
    return num, func(interval=interval, **kwargs)


def multi_process(cpu_num, interval_list, func, outf, mismatchf, **kwargs):
    cpu_count = min(cpu_num, multiprocessing.cpu_count()-1, len(interval_list))
    interval_split = np.array_split(interval_list, cpu_count)
    # pool = multiprocessing.Pool(processes=cpu_count)
    with multiprocessing.get_context("spawn").Pool() as pool:
        results = pool.map(_run_func, [(func, interval, kwargs, i) for i, interval in enumerate(interval_split)])
        # pool.close()
        results = sorted(results, key=lambda x: x[0])
        for _, result in results:
            outf.write("".join(result[-2]))
            if mismatchf is not None:
                mismatchf.write("".join(result[-1]))
        return results


def inTaz(options, edge, tazID, isOrigin):
    if not hasattr(options, "tazEdges"):
        # tazID -> (originEdges, destEdges)
        options.tazEdges = defaultdict(lambda: (set(), set()))
        for tazFile in options.tazFiles:
            for taz in sumolib.xml.parse(tazFile, 'taz'):
                if taz.edges:
                    edgeIDs = taz.edges.split()
                    options.tazEdges[taz.id] = (set(edgeIDs), set(edgeIDs))
                if taz.tazSource:
                    for ts in taz.tazSource:
                        options.tazEdges[taz.id][0].add(ts.id)
                if taz.tazSink:
                    for ts in taz.tazSink:
                        options.tazEdges[taz.id][1].add(ts.id)
    result = edge in options.tazEdges[tazID][0 if isOrigin else 1]
    # print(edge, tazID, isOrigin, options.tazEdges[tazID][0 if isOrigin else 1], result)
    return result


def getIntervals(options):
    countFiles = options.turnFiles + options.turnRatioFiles + options.edgeDataFiles + options.odFiles
    begin, end, interval = parseTimeRange(countFiles)
    if options.begin is not None:
        begin = parseTime(options.begin)
    if options.end is not None:
        end = parseTime(options.end)
    if options.interval is not None:
        interval = parseTime(options.interval)
    elif not countFiles:
        interval = end - begin
    numIntervals = int((end - begin) // interval)
    if (end - begin) % interval != 0:
        numIntervals += 1

    # init departDist after begin and end are known, store in options for
    # easier handover to solveInterval
    options.departDist = None
    if hasattr(options, "departDistVals") and options.departDistVals:
        options.departDist = DepartDist(options.departDistVals, begin, end)
    if hasattr(options, "timeline") and options.timeline:
        if len(options.timeline) % numIntervals != 0:
            print("Warning! Number of intervals does not match length of timeline.", file=sys.stderr)
        s = sum(options.timeline)
        agg = len(options.timeline) // numIntervals
        vals = [sum(options.timeline[i:i+agg]) for i in range(0, len(options.timeline), agg)]
        scales = [numIntervals * v / s for v in vals]
    else:
        scales = numIntervals * [1.0]

    return [(begin + i * interval, begin + (i + 1) * interval, s) for i, s in enumerate(scales)]


def getOverlap(begin, end, iBegin, iEnd):
    """return overlap of the given intervals as fraction"""
    if iEnd <= begin or end <= iBegin:
        return 0  # no overlap
    elif iBegin >= begin and iEnd <= end:
        return 1  # data interval fully within requested interval
    elif iBegin <= begin and iEnd >= end:
        return (end - begin) / (iEnd - iBegin)  # only part of the data interval applies to the requested interval
    elif iBegin <= begin and iEnd <= end:
        return (iEnd - begin) / (iEnd - iBegin)  # partial overlap
    else:
        return (end - iBegin) / (iEnd - iBegin)  # partial overlap


def parseTurnCounts(interval, attr, warn):
    if interval.edgeRelation is not None:
        for edgeRel in interval.edgeRelation:
            via = [] if edgeRel.via is None else edgeRel.via.split(' ')
            edges = tuple([edgeRel.attr_from] + via + [edgeRel.to])
            value = [getattr(edgeRel, a) for a in attr]
            yield edges, value
    elif interval.tazRelation is None and warn:
        sys.stderr.write("Warning: No edgeRelations in interval from=%s to=%s\n" % (interval.begin, interval.end))


def parseTazCounts(interval, attr, warn):
    if interval.tazRelation is not None:
        for tazRel in interval.tazRelation:
            tazs = tuple([tazRel.attr_from] + [tazRel.to])
            value = [getattr(tazRel, a) for a in attr]
            yield tazs, value
    elif interval.edgeRelation is None and warn:
        sys.stderr.write("Warning: No tazRelations in interval from=%s to=%s\n" % (interval.begin, interval.end))


def parseEdgeCounts(interval, attr, warn):
    if interval.edge is not None:
        for edge in interval.edge:
            yield (edge.id,), [getattr(edge, a) for a in attr]
    elif warn:
        sys.stderr.write("Warning: No edges in interval from=%s to=%s\n" % (interval.begin, interval.end))


def parseDataIntervals(parseFun, fnames, begin, end, allRoutes, attr, options,
                       isOrigin=False, isDest=False, isRatio=False, isTaz=False, warn=False, intervalScale=1.0):
    locations = {}  # edges -> CountData
    result = []
    if attr is None or attr == "None":
        return result
    for fname in fnames:
        for interval in sumolib.xml.parse(fname, 'interval', heterogeneous=True):
            iBegin = parseTime(interval.begin)
            iEnd = parseTime(interval.end)
            overlap = 1 if isRatio else getOverlap(begin, end, iBegin, iEnd)
            if overlap > 0:
                # print(begin, end, interval.begin, interval.end, "overlap:", overlap)
                for edges, value in parseFun(interval, attr, warn):
                    try:
                        value = sum([float(v) for v in value])
                    except TypeError:
                        if warn:
                            print("Warning: Missing '%s' value in file '%s' for edge(s) '%s'" %
                                  (attr, fname, ' '.join(edges)), file=sys.stderr)
                        continue
                    firstData = False
                    if edges not in locations:
                        result.append(CountData(0, edges, allRoutes, isOrigin, isDest, isRatio, isTaz, options))
                        locations[edges] = result[-1]
                        firstData = True
                    elif (isOrigin and isDest) != (locations[edges].isOrigin and locations[edges].isDest):
                        print("Warning: Edge relation '%s' occurs as turn relation and also as OD-relation" %
                              ' '.join(edges), file=sys.stderr)
                    elif isRatio != locations[edges].isRatio:
                        print("Warning: Edge relation '%s' occurs as turn relation and also as turn-ratio" %
                              ' '.join(edges), file=sys.stderr)
                    elif not warn and overlap == 1 and begin == iBegin and end == iEnd:
                        # In 'Warn' mode we are parsing the whole time range at once so duplicate occurences
                        # are expected. Hence we warn only in the context of solveInterval where 'warn=False'.
                        print("Edge %s'%s' occurs more than once in interval %s-%s" % (
                            "relation " if len(edges) > 1 else "",
                            ' '.join(edges),
                            interval.begin, interval.end),
                            file=sys.stderr)
                    value *= overlap
                    if iBegin <= begin and iEnd >= end:
                        value *= intervalScale
                    if not isRatio:
                        value = int(value)
                    if value < 0:
                        if warn:
                            print("Ignoring negative count %s for edge(s) '%s'" % (
                                value, " ".join(edges)), file=sys.stderr)
                    elif firstData or options.merge_strategy == "sum":
                        locations[edges].addCount(value)
    return result


def parseTimeRange(fnames):
    begin = 1e20
    end = 0
    minInterval = 1e20
    for fname in fnames:
        for interval in sumolib.xml.parse(fname, 'interval'):
            iBegin = parseTime(interval.begin)
            iEnd = parseTime(interval.end)
            begin = min(begin, iBegin)
            end = max(end, iEnd)
            minInterval = min(minInterval, iEnd - iBegin)
    return begin, end, minInterval


def hasCapacity(dataIndices, countData, routeIndex=None, remove=False):
    for i in dataIndices:
        if not countData[i].canUse(routeIndex, remove):
            return False
    return True


def updateOpenRoutes(openRoutes, routeUsage, countData, remove=False):
    return [r for r in openRoutes if hasCapacity(routeUsage[r], countData, r, remove)]


def updateOpenCounts(openCounts, countData, openRoutes):
    return list(filter(lambda i: countData[i].routeSet.intersection(openRoutes), openCounts))


def optimize(options, countData, routes, priorRouteCounts, routeUsage, intervalCount, rng):
    """ use relaxtion of the ILP problem for picking the number of times that each route is used
    x = usageCount vector (count for each route index)
    c = weight vector (vector of 1s)
    A_eq = routeUsage encoding
    b_eq = counts

    Rationale:
      c: costs for using each route,
         when minimizing x @ c, routes that pass multiple counting stations are getting an advantage

    """
    import scipy.optimize as opt

    exactCounts = [cd for cd in countData if not cd.isMax]
    maxCounts = [cd for cd in countData if cd.isMax]
    m = len(exactCounts)

    countedUsage = getCountedUsage(routeUsage, countData)
    relevantRoutes = [i for i in range(routes.number) if len(countedUsage[i]) >= options.minCount]
    priorRelevantRouteCounts = [priorRouteCounts[r] for r in relevantRoutes]
    k = len(relevantRoutes)
    if k == 0:
        return priorRouteCounts

    if options.optimize == "full":
        # allow changing all prior usedRoutes
        bounds = None
    else:
        u = int(options.optimize)
        if u == 0:
            print("Optimization skipped")
            return
        # limited optimization: change prior routeCounts by at most u per route
        bounds = [(max(0, p - u), p + u) for p in priorRelevantRouteCounts] + [(0, None)] * m

    # Ax <= b
    # Ax + s = b
    # min s
    # -> x2 = [x, s]

    if m > 0:
        A = np.zeros((m, k))
        for i in range(0, m):
            for j in range(0, k):
                A[i][j] = int(relevantRoutes[j] in exactCounts[i].routeSet)
        A_eq = np.concatenate((A, np.identity(m)), 1)
        b = np.asarray([cd.origCount for cd in exactCounts])
    else:
        A_eq = None
        b = None

    # minimization objective [routeCounts] + [slack]
    c = [options.minimizeVehs] * k + [1] * m

    ubRows = []
    ubVals = []
    for cd in maxCounts:
        row = np.zeros(k + m)
        if cd.isRatio:
            rMax = cd.origCount
            for j, r in enumerate(relevantRoutes):
                inTurn = 1.0 if r in cd.turnRouteSet else 0.0
                inOther = 1.0 if r in cd.otherRouteSet else 0.0
                if inTurn or inOther:
                    row[j] = (1.0 - rMax) * inTurn - rMax * inOther
            ubRows.append(row)
            ubVals.append(0.0)
        else:
            for j, r in enumerate(relevantRoutes):
                if r in cd.routeSet:
                    row[j] = 1.0
            ubRows.append(row)
            ubVals.append(float(cd.origCount))

    if intervalCount is not None:
        # add inequality to ensure that we stay below intervalCount
        # sum of routes < intervalCount
        # A_ub * x <= b_ub
        row = np.zeros(k + m)
        row[:k] = 1.0
        ubRows.append(row)
        ubVals.append(float(intervalCount))

    if ubRows:
        A_ub = np.vstack(ubRows)
        b_ub = np.asarray(ubVals)
    else:
        A_ub = None
        b_ub = None

    # print("k=%s" % k)
    # print("m=%s" % m)
    # print("A_eq (%s) %s" % (A_eq.shape, A_eq))
    # print("b (%s) %s" % (len(b), b))
    # print("c (%s) %s" % (len(c), c))
    # print("bounds (%s) %s" % (len(bounds) if bounds is not None else "-", bounds))

    linProgOpts = {}
    if options.verbose:
        linProgOpts["disp"] = True

    res = opt.linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b, bounds=bounds, options=linProgOpts)

    if res.success:
        sys.stdout.flush()
        print("Optimization succeeded")
        routeCountsR = res.x[:k]  # cut of slack variables
        # translate to original route indices
        # routeCounts = [0] * routes.number
        routeCountsRounded = [0] * routes.number
        for index, count in zip(relevantRoutes, routeCountsR):
            # routeCounts[index] = count
            frac, countRound = modf(count)
            if rng.random() < frac:
                countRound += 1
            routeCountsRounded[index] = int(countRound)

        # print("priorRouteCounts", priorRouteCounts)
        # print("relevantRoutes", relevantRoutes)
        # print("priorRelevantRouteCounts", priorRelevantRouteCounts)
        # print("routeCountsR", routeCountsR)
        # print("routeCounts", routeCounts)
        # slack = res.x[k:]
        # print("routeCounts (n=%s, sum=%s, intSum=%s, roundSum=%s) %s" % (
        #    len(routeCounts),
        #    sum(routeCounts),
        #    sum(map(int, routeCounts)),
        #    sum(map(round, routeCounts)),
        #    routeCounts))
        # print("slack (n=%s, sum=%s) %s" % (len(slack), sum(slack), slack))
        return routeCountsRounded
        # print("#usedRoutes=%s" % len(usedRoutes))
        # update countData
    else:
        print("Optimization failed")
        return priorRouteCounts


def zero():
    # cannot pickle lambda for multiprocessing
    return 0


def initTurnRatioSiblings(routes, countData, turnTotal):
    ratioIndices = set()
    # todo: use routes to complete incomplete sibling lists
    ratioOrigins = defaultdict(list)
    for cd in countData:
        if cd.isRatio and not cd.isMax:
            ratioOrigins[cd.edgeTuple[0]].append(cd)
            ratioIndices.add(cd.index)
            cd.origCount /= turnTotal

    for edge, cDs in ratioOrigins.items():
        for cd in cDs:
            cd.ratioSiblings = cDs
    return ratioIndices


def resetCounts(usedRoutes, routeUsage, countData):
    for cd in countData:
        cd.count = cd.origCount
        cd.assignedCount = 0
        cd.turnCount = 0
        cd.otherCount = 0
    for r, usage in enumerate(usedRoutes):
        if usage:
            for i in routeUsage[r]:
                countData[i].use(usage, r)


def negateCounts(countData):
    for cd in countData:
        cd.count *= -1
        cd.assignedCount *= -1


def getRouteUsage(routes, countData):
    """store which counting locations are used by each route (using countData index)"""
    routeUsage = [set() for r in routes.unique]
    for i, cd in enumerate(countData):
        for routeIndex in cd.routeSet:
            routeUsage[routeIndex].add(i)
    return routeUsage


def getCountedUsage(routeUsage, countData):
    if not any(cd.isMax for cd in countData):
        return routeUsage
    return [{i for i in usage if not countData[i].isMax} for usage in routeUsage]


def initTotalCounts(options, routes, intervals, b, e):
    """initialize time line for options.totalCount if the number of input vehicles/persons should be preserved
    or in case a single value was given for multiple intervals
    """
    if options.totalCount == PRESERVE_INPUT_COUNT:
        element = 'person' if options.pedestrians else 'vehicle'
        options.totalCount = [0] * len(intervals)
        interval = e - b if len(intervals) == 1 else intervals[0][1] - intervals[0][0]
        numVehs = 0
        numExcluded = 0
        for routefile in options.routeFiles:
            for veh in sumolib.xml.parse(routefile, [element], heterogeneous=True):
                numVehs += 1
                depart = parseTime(veh.depart)
                if depart >= b and depart <= e:
                    iIndex = int((depart - b) / interval)
                    if depart == e:
                        iIndex -= 1
                    assert iIndex < len(options.totalCount)
                    options.totalCount[iIndex] += 1
                else:
                    numExcluded += 1
        if options.verbose:
            if len(intervals) == 1:
                print("Using total count of %s corresponding to input %s count" % (
                      numVehs - numExcluded, element))
            else:
                print("Using total count of %s in proportion to input %s counts: %s" % (
                      numVehs - numExcluded, element, ','.join(map(str, options.totalCount))))
        if numExcluded > 0:
            print("Ignored %s %ss because they depart outside the configured time range [%s, %s]" %
                  (numExcluded, element, humanReadableTime(b), humanReadableTime(e)),
                  file=sys.stderr)

    elif len(options.totalCount) != len(intervals):
        if len(options.totalCount) == 1:
            # split proportionally
            countSums = []
            for begin, end, scale in intervals:
                countData = parseCounts(options, routes, begin, end, False, scale)
                countSums.append(sum(cd.origCount for cd in countData if not cd.isMax))
            countSumTotal = sum(countSums)
            if countSumTotal == 0:
                countSums = [1] * len(intervals)
                countSumTotal = len(intervals)
            origTotal = options.totalCount[0]
            options.totalCount = [int(ceil(origTotal * s / countSumTotal)) for s in countSums]
            if options.verbose:
                print("Splitting total count of %s in proportion to interval counting data: %s" % (
                    origTotal, ','.join(map(str, options.totalCount))))
        else:
            sys.stderr.write("Error: --total-count must be a single value" +
                             " or match the number of data intervals (%s)" % len(intervals))
            sys.exit()


def _sample_skewed(sampleSet, rng, probabilityMap):
    # build cumulative distribution function for weighted sampling
    cdf = []
    total = 0
    population = tuple(sampleSet)
    for element in population:
        total += probabilityMap[element]
        cdf.append(total)

    value = rng.rand() * total
    return population[np.searchsorted(cdf, value)]


def _solveIntervalMP(options, routes, interval, cpuIndex):
    output_list = []
    rng = np.random.RandomState(options.seed + cpuIndex)
    for i, (begin, end, scale) in enumerate(interval):
        local_outf = StringIO()
        local_mismatch_outf = StringIO() if options.mismatchOut else None
        intervalPrefix = "%s_" % int(begin)
        intervalCount = options.totalCount[i] if options.totalCount else None
        uFlow, oFlow, gehOKPerc, ratioPerc, inputCount, usedRoutes, local_outf = solveInterval(
            options, routes, begin, end, intervalPrefix, local_outf, local_mismatch_outf, rng, intervalCount, scale)

        output_list.append([begin, uFlow, oFlow, gehOKPerc, ratioPerc, inputCount, usedRoutes, local_outf.getvalue(),
                            local_mismatch_outf.getvalue() if options.mismatchOut else None])
    output_lst = list(zip(*output_list))
    return output_lst


def parseCounts(options, routes, b, e, warn, intervalScale):
    countData = (parseDataIntervals(parseTurnCounts, options.turnFiles, b, e,
                                    routes, options.turnAttr, options=options, warn=warn,
                                    intervalScale=intervalScale)
                 + parseDataIntervals(parseTurnCounts, options.turnRatioFiles, b, e,
                                      routes, options.turnRatioAttr, options=options, isRatio=True, warn=warn,
                                      intervalScale=intervalScale)
                 + parseDataIntervals(parseEdgeCounts, options.edgeDataFiles, b, e,
                                      routes, options.edgeDataAttr, options=options, warn=warn,
                                      intervalScale=intervalScale)
                 + parseDataIntervals(parseTurnCounts, options.odFiles, b, e,
                                      routes, options.turnAttr, options=options,
                                      isOrigin=True, isDest=True, warn=warn, intervalScale=intervalScale)
                 + parseDataIntervals(parseEdgeCounts, options.edgeDataFiles, b, e,
                                      routes, options.departAttr, options=options, isOrigin=True, warn=warn,
                                      intervalScale=intervalScale)
                 + parseDataIntervals(parseEdgeCounts, options.edgeDataFiles, b, e,
                                      routes, options.arrivalAttr, options=options, isDest=True, warn=warn,
                                      intervalScale=intervalScale)
                 )
    if options.tazFiles is not None:
        countData += parseDataIntervals(parseTazCounts, options.odFiles, b, e,
                                        routes, options.turnAttr, options=options,
                                        isTaz=True, warn=warn, intervalScale=intervalScale)
    if getattr(options, "hasNetConstraints", False) and routes.unique:
        routes.ensureEdgeIndex()
        hours = (e - b) / 3600.0
        if options.edgeHourlyMaxFlow:
            exactEdgeCounts = {
                cd.edgeTuple[0]: cd.origCount for cd in countData
                if len(cd.edgeTuple) == 1 and not cd.isOrigin and not cd.isDest
                and not cd.isRatio and not cd.isTaz and not cd.isMax
            }
            for edgeID in sorted(routes.edge2routes):
                if edgeID in options.edgeHourlyMaxFlow:
                    maxCount = int(options.edgeHourlyMaxFlow[edgeID] * hours)
                    if edgeID not in exactEdgeCounts or exactEdgeCounts[edgeID] > maxCount:
                        countData.append(CountData(
                            maxCount, (edgeID,), routes, False, False, False, False, options,
                            isMax=True, routeSet=routes.edge2routes[edgeID]))
        if options.maxTurnFlow is not None:
            exactTurnCounts = {
                cd.edgeTuple: cd.origCount for cd in countData
                if len(cd.edgeTuple) == 2 and not cd.isOrigin and not cd.isDest
                and not cd.isRatio and not cd.isTaz and not cd.isMax and options.turnMaxGap == 0
            }
            for pair in sorted(options.turnaroundPairs):
                if pair in routes.pair2routes:
                    hourly = options.maxTurnFlow if pair in options.allowedTurnaroundPairs else 0.0
                    maxCount = int(hourly * hours)
                    if pair not in exactTurnCounts or exactTurnCounts[pair] > maxCount:
                        countData.append(CountData(
                            maxCount, pair, routes, False, False, False, False, options,
                            isMax=True, routeSet=routes.pair2routes[pair]))
        if options.maxTurnRatio is not None:
            turnByOrigin = defaultdict(list)
            for pair in sorted(options.turnaroundPairs):
                if pair in routes.pair2routes:
                    if pair not in options.allowedTurnaroundPairs:
                        countData.append(CountData(
                            0, pair, routes, False, False, False, False, options,
                            isMax=True, routeSet=routes.pair2routes[pair]))
                    else:
                        turnByOrigin[pair[0]].append(pair[1])
            for origin in sorted(turnByOrigin):
                turnTargets = turnByOrigin[origin]
                turnRoutes = set()
                for t in turnTargets:
                    turnRoutes.update(routes.pair2routes[(origin, t)])
                otherRoutes = set()
                for toID in routes.from2to[origin]:
                    if (origin, toID) not in options.turnaroundPairs:
                        otherRoutes.update(routes.pair2routes[(origin, toID)])
                countData.append(CountData(
                    options.maxTurnRatio, (origin, turnTargets[0]), routes,
                    False, False, True, False, options, isMax=True,
                    routeSet=(turnRoutes | otherRoutes),
                    turnRouteSet=turnRoutes, otherRouteSet=otherRoutes))
    for i, cd in enumerate(countData):
        cd.index = i
    return countData


def hasODCount(cdIndices, countData):
    for i in cdIndices:
        cd = countData[i]
        if cd.isTaz or (cd.isOrigin and cd.isDest):
            return True
    return False


def initOpen(options, routes, routeUsage, countData, unrestricted, remove=False, routeCounts=None):
    candidates = range(0, routes.number)
    if remove and routeCounts is not None and getattr(options, "hasNetConstraints", False):
        candidates = [r for r in candidates if routeCounts[r] > 0]
    openRoutes = updateOpenRoutes(candidates, routeUsage, countData, remove)
    openRoutes = [r for r in openRoutes if r not in unrestricted]
    if options.odFiles and not options.extraOD:
        openRoutes = [r for r in openRoutes if hasODCount(routeUsage[r], countData)]
    eligibleCounts = [
        i for i, cd in enumerate(countData)
        if not cd.isMax or (remove and not cd.isRatio and cd.count > 0)
    ]
    openCounts = updateOpenCounts(eligibleCounts, countData, openRoutes)
    return openRoutes, openCounts


def getHourFraction(options, begin, end):
    if options.gehScale is None:
        return (end - begin) / 3600.0
    else:
        return 1 / options.gehScale


def solveInterval(options, routes, begin, end, intervalPrefix, outf, mismatchf, rng, intervalCount, intervalScale=1.0):
    countData = parseCounts(options, routes, begin, end, False, intervalScale)

    ratioIndices = None
    if options.turnRatioFiles:
        ratioIndices = initTurnRatioSiblings(routes, countData, options.turnRatioTotal)

    routeUsage = getRouteUsage(routes, countData)
    countedUsage = getCountedUsage(routeUsage, countData)
    unrestricted_list = [r for r, usage in enumerate(countedUsage) if len(usage) < options.minCount]
    unrestricted = set(unrestricted_list)
    if options.verbose and len(unrestricted) > 0:
        if options.minCount == 1:
            print("Ignored %s routes which do not pass any counting location" % len(unrestricted))
        else:
            print("Ignored %s routes which pass fewer than %s counting location" % (
                len(unrestricted), options.minCount))

    openRoutes, openCounts = initOpen(options, routes, routeUsage, countData, unrestricted)

    routeCounts = [0] * routes.number  # hold the use-count for each route
    numSampled = 0
    if options.initInput:
        isLast = getattr(options, 'totalEnd', end) == end
        singleInterval = getattr(options, 'singleInterval', True)
        for e, d in zip(routes.all, routes.departs):
            if (d is None and singleInterval) or (
                    d is not None and begin <= d and (d < end or (isLast and d == end))):
                routeCounts[routes.edges2index[e]] += 1
        resetCounts(routeCounts, routeUsage, countData)

        if options.initInputRemove:
            fully_unrestricted = set([r for r, usage in enumerate(countedUsage) if len(usage) == 0
                                      and not any(countData[i].count < 0 for i in routeUsage[r])])
            negateCounts(countData)
            openRoutes, openCounts = initOpen(
                options, routes, routeUsage, countData, fully_unrestricted, remove=True, routeCounts=routeCounts)
            routeCounts, removed = sampleRoutes(options, rng, routes, countData, routeUsage, openRoutes, openCounts,
                                                None, 0, None, routeCounts, remove=True,
                                                unrestricted=fully_unrestricted)
            if removed < 0:
                print("  Removed %s routes from input to reduce overflow" % -removed)
            negateCounts(countData)

        numSampled = sum(routeCounts)
        openRoutes, openCounts = initOpen(options, routes, routeUsage, countData, unrestricted)

    if options.optimize != "full" and not options.noSampling:
        routeCounts, numSampled = sampleRoutes(options, rng, routes, countData, routeUsage, openRoutes, openCounts,
                                               ratioIndices, numSampled, intervalCount, routeCounts,
                                               unrestricted=unrestricted)

    totalMismatch = sum([cd.count for cd in countData if not cd.isMax])  # noqa
    hasMaxOverflow = any(
        (cd.isMax and not cd.isRatio and cd.count < 0)
        or (cd.isMax and cd.isRatio and (1.0 - cd.origCount) * cd.turnCount > cd.origCount * cd.otherCount + 1e-9)
        for cd in countData
    )

    if (totalMismatch > 0 or hasMaxOverflow) and options.optimize is not None:
        if options.verbose:
            print("Starting optimization for interval [%s, %s] (mismatch %s)" % (
                begin, end, totalMismatch))
            sys.stdout.flush()
        routeCounts = optimize(options, countData, routes, routeCounts, routeUsage, intervalCount, rng)
        resetCounts(routeCounts, routeUsage, countData)
        numSampled = sum(routeCounts)

    if intervalCount is not None and numSampled < intervalCount:
        if unrestricted:
            if options.minCount != 1:
                # ensure that we only sample from routes that do not pass any counting locations
                unrestricted_list = [r for r, usage in enumerate(countedUsage) if len(usage) == 0]
            if getattr(options, "hasNetConstraints", False):
                unrestricted_list = updateOpenRoutes(unrestricted_list, routeUsage, countData)
            unrestricted = set(unrestricted_list)

            while numSampled < intervalCount and unrestricted_list:
                if options.weighted:
                    routeIndex = _sample_skewed(unrestricted, rng, routes.probabilities)
                else:
                    routeIndex = rng.choice(unrestricted_list)
                routeCounts[routeIndex] += 1
                assert len(countedUsage[routeIndex]) == 0
                numSampled += 1
                if routeUsage[routeIndex]:
                    for dataIndex in routeUsage[routeIndex]:
                        countData[dataIndex].use(1, routeIndex)
                    unrestricted_list = [
                        r for r in range(routes.number)
                        if len(countedUsage[r]) == 0 and hasCapacity(routeUsage[r], countData, r)
                    ]
                    unrestricted = set(unrestricted_list)
            if numSampled < intervalCount:
                print("Cannot fulfill total interval count of %s due to lack of unrestricted routes" % intervalCount,
                      file=sys.stderr)
        else:
            print("Cannot fulfill total interval count of %s due to lack of unrestricted routes" % intervalCount,
                  file=sys.stderr)

    if any(routeCounts):
        usedRoutes = writeRoutes(options, rng, outf, routes, routeCounts, begin, end, intervalPrefix)
    else:
        usedRoutes = []

    underflow = sumolib.miscutils.Statistics("underflow locations")
    overflow = sumolib.miscutils.Statistics("overflow locations")
    gehStats = sumolib.miscutils.Statistics("GEH")
    ratioStats = sumolib.miscutils.Statistics("turnRatio")
    numGehOK = 0.0
    gehOKPerc = 100
    ratioPerc = None
    hourFraction = getHourFraction(options, begin, end)
    totalCount = 0
    totalOrigCount = 0
    totalRatioCount = 0
    hasMeasuredData = any(not cd.isMax for cd in countData)
    for cd in countData:
        if cd.isMax:
            if not cd.isRatio and cd.count < 0:
                overflow.add(cd.count, cd.edgeTuple)
            continue
        if cd.isRatio:
            aProb = setPrecision("%.2f", options.precision) % cd.assignedProbability()
            cdID = "[%s] %s %s" % (' '.join(cd.edgeTuple), cd.origCount, aProb)
            ratioStats.add(cd.assignedProbability() - cd.origCount, cdID)
            totalRatioCount += cd.assignedCount
            continue
        localCount = cd.origCount - cd.count
        totalCount += localCount
        totalOrigCount += cd.origCount
        if cd.count > 0:
            underflow.add(cd.count, cd.edgeTuple)
        elif cd.count < 0:
            overflow.add(cd.count, cd.edgeTuple)
        origHourly = cd.origCount / hourFraction
        localHourly = localCount / hourFraction
        geh = sumolib.miscutils.geh(origHourly, localHourly)
        if geh < options.gehOk:
            numGehOK += 1
        cdID = "[%s] %s %s" % (' '.join(cd.edgeTuple), int(origHourly), int(localHourly))
        gehStats.add(geh, cdID)

    gehInfo = ""
    ratioInfo = ""
    if gehStats.count() > 0:
        countPercentage = "%.2f%%" % (100 * totalCount / float(totalOrigCount)) if totalOrigCount else "-"
        gehOKPerc = 100 * numGehOK / float(gehStats.count()) if hasMeasuredData else 100
        gehOK = "%.2f%%" % gehOKPerc if hasMeasuredData else "-"
        gehInfo = "total count %s (%s) at %s locations. GEH<%s for %s" % (
            totalCount, countPercentage,
            gehStats.count(),
            options.gehOk, gehOK)

    if ratioStats.count() > 0:
        if gehStats.count() > 0:
            ratioInfo = " and "
        ratioPerc = ratioStats.avg_abs() * 100
        ratioInfo += setPrecision("avg ratio mismatch %.2f%% at %s ratio locations (count %s)", options.precision) % (
            ratioPerc, ratioStats.count(), totalRatioCount)

    outputIntervalPrefix = "" if intervalPrefix == "" else "%s: " % int(begin)
    print("%sWrote %s routes (%s distinct) %s%s%s" % (
        outputIntervalPrefix,
        sum(routeCounts), len([c for c in routeCounts if c != 0]),
        ("achieving " if hasMeasuredData else "no data"),
        gehInfo, ratioInfo))

    if options.verboseHistogram:
        edgeCount = sumolib.miscutils.Statistics("route edge count", histogram=True)
        detectorCount = sumolib.miscutils.Statistics("route detector count", histogram=True)
        for i, r in enumerate(usedRoutes):
            edgeCount.add(len(routes.unique[r]), i)
            detectorCount.add(len(countedUsage[r]), i)
        print("result %s" % edgeCount)
        print("result %s" % detectorCount)
        print(gehStats)

    if underflow.count() > 0:
        print("Warning: %s (total %s)" % (underflow, sum(underflow.values)))
    if overflow.count() > 0:
        print("Warning: %s (total %s)" % (overflow, sum(overflow.values)))
    sys.stdout.flush()  # needed for multiprocessing

    if mismatchf:
        writeMismatch(options, mismatchf, countData, begin, end)

    return sum(underflow.values), sum(overflow.values), gehOKPerc, ratioPerc, totalOrigCount, routeCounts, outf


def sampleRoutes(options, rng, routes, countData, routeUsage, openRoutes, openCounts,
                 ratioIndices, numSampled, intervalCount, routeCounts, remove=False, unrestricted=None):
    """pick a random counting location and select a new route that passes it until
       all counts are satisfied or no routes can be used anymore """
    if unrestricted is None:
        unrestricted = set()
    maxTurnRatioIndices = [cd.index for cd in countData if cd.isMax and cd.isRatio]
    while openCounts:
        if intervalCount is not None and numSampled >= intervalCount:
            break

        if ratioIndices and intervalCount is None:
            realCounts = [cdi for cdi in openCounts if cdi not in ratioIndices]
            if not realCounts:
                if numSampled == 0:
                    print("Stopped sampling routes because only ratios are still open."
                          + " Set option --total-count to sample ratios without local counts",
                          file=sys.stderr)
                break

        if options.weighted:
            routeIndex = _sample_skewed(openRoutes, rng, routes.probabilities)
        else:
            # sampling equally among open counting locations appears to
            # improve GEH but it would also introduce a bias in the loaded
            # route probabilities
            cd = countData[rng.choice(openCounts)]
            routeIndex = rng.choice([r for r in openRoutes if r in cd.routeSet])
        if remove:
            numSampled -= 1
            routeCounts[routeIndex] -= 1
        else:
            numSampled += 1
            routeCounts[routeIndex] += 1

        for dataIndex in routeUsage[routeIndex]:
            countData[dataIndex].use(1, routeIndex)

        if ratioIndices:
            for dataIndex in routeUsage[routeIndex]:
                countData[dataIndex].updateTurnRatioCounts(openRoutes, openCounts, True)
            if maxTurnRatioIndices and not remove:
                for mIdx in maxTurnRatioIndices:
                    mcd = countData[mIdx]
                    if routeIndex in mcd.otherRouteSet and mcd.canAddTurn():
                        for rI in sorted(mcd.turnRouteSet):
                            if rI not in unrestricted and rI not in openRoutes:
                                if not options.odFiles or options.extraOD or hasODCount(routeUsage[rI], countData):
                                    openRoutes.append(rI)
            # this is the old and slow way to update things
            openRoutes = updateOpenRoutes(openRoutes, routeUsage, countData, remove)
            if maxTurnRatioIndices and not remove:
                for i, cd in enumerate(countData):
                    if not cd.isMax and cd.count > 0 and i not in openCounts:
                        openCounts.append(i)
            openCounts = updateOpenCounts(openCounts, countData, openRoutes)

        elif maxTurnRatioIndices and not remove:
            closedRoutes = set()
            for dataIndex in routeUsage[routeIndex]:
                cd = countData[dataIndex]
                if cd.isMax and cd.isRatio:
                    if routeIndex in cd.turnRouteSet:
                        for r in cd.turnRouteSet:
                            if not cd.canUse(r):
                                closedRoutes.add(r)
                elif cd.count == 0:
                    if dataIndex in openCounts:
                        openCounts.remove(dataIndex)
                    closedRoutes.update(cd.routeSet)

            if closedRoutes:
                cdRecheck = set()
                openRoutes2 = []
                for r in openRoutes:
                    if r in closedRoutes:
                        cdRecheck.update(routeUsage[r])
                    else:
                        openRoutes2.append(r)
                openRoutes = openRoutes2
                closedCounts = [c for c in cdRecheck if not countData[c].routeSet.intersection(openRoutes)]
                if closedCounts:
                    openCounts = [c for c in openCounts if c not in closedCounts]

            openRouteSet = None
            for dataIndex in routeUsage[routeIndex]:
                cd = countData[dataIndex]
                if cd.isMax and cd.isRatio and routeIndex in cd.otherRouteSet and cd.canAddTurn():
                    if openRouteSet is None:
                        openRouteSet = set(openRoutes)
                    for rI in sorted(cd.turnRouteSet):
                        if (rI not in openRouteSet and rI not in unrestricted
                                and (not options.odFiles or options.extraOD or hasODCount(routeUsage[rI], countData))
                                and hasCapacity(routeUsage[rI], countData, rI)):
                            openRoutes.append(rI)
                            openRouteSet.add(rI)
                            for cIdx in routeUsage[rI]:
                                if not countData[cIdx].isMax and countData[cIdx].count > 0 and cIdx not in openCounts:
                                    openCounts.append(cIdx)

        else:
            # update openRouts and openCounts only if needed
            closedRoutes = set()
            for dataIndex in routeUsage[routeIndex]:
                cd = countData[dataIndex]
                if cd.count == 0:
                    if dataIndex in openCounts:
                        openCounts.remove(dataIndex)
                    for r in cd.routeSet:
                        closedRoutes.add(r)

            if remove and routeCounts[routeIndex] == 0:
                closedRoutes.add(routeIndex)

            if closedRoutes:
                cdRecheck = set()
                openRoutes2 = []
                for r in openRoutes:
                    if r in closedRoutes:
                        for dataIndex in routeUsage[r]:
                            cdRecheck.add(dataIndex)
                    else:
                        openRoutes2.append(r)
                openRoutes = openRoutes2
                closedCounts = [c for c in cdRecheck if not countData[c].routeSet.intersection(openRoutes)]
                if closedCounts:
                    openCounts = [c for c in openCounts if c not in closedCounts]

    return routeCounts, numSampled


def writeRoutes(options, rng, outf, routes, routeCounts, begin, end, intervalPrefix):
    outf.write('<!-- begin="%s" end="%s" -->\n' % (begin, end))
    usedRoutes = []  # simple list of route indices with
    for r, usage in enumerate(routeCounts):
        usedRoutes += [r] * usage
    rng.shuffle(usedRoutes)

    if options.writeRouteIDs:
        for routeIndex in sorted(set(usedRoutes)):
            routes.write(outf, options.prefix, intervalPrefix, routeIndex, routeCounts[routeIndex])
        outf.write('\n')
    elif options.writeRouteDist:
        outf.write('    <routeDistribution id="%s%s%s">\n' % (
                   options.prefix, intervalPrefix, options.writeRouteDist))
        for routeIndex in sorted(set(usedRoutes)):
            routes.write(outf, options.prefix, intervalPrefix, routeIndex,
                         routeCounts[routeIndex], writeDist=True)
        outf.write('    </routeDistribution>\n\n')

    routeID = options.writeRouteDist

    if options.writeFlows is None:
        if options.departDist:
            departs = options.departDist.sample(rng, len(usedRoutes), begin, end)
        else:
            departs = [rng.uniform(begin, end) for ri in usedRoutes]
        departs.sort()
        objects = []  # sort again if keepAttrs is active
        for i, routeIndex in enumerate(usedRoutes):
            if options.writeRouteIDs:
                routeID = routeIndex
            vehID = options.prefix + intervalPrefix + str(i)
            depart = departs[i]
            attrs = options.vehattrs
            if options.keepAttrs:
                singleInterval = getattr(options, 'singleInterval', True)
                isLast = getattr(options, 'totalEnd', end) == end
                if singleInterval:
                    vehID, depart, attrs = routes.sampleAttrs(rng, vehID, depart, routeIndex)
                else:
                    vehID, depart, attrs = routes.sampleAttrs(rng, vehID, depart, routeIndex, begin, end, isLast)
            objects.append((depart, vehID, attrs, routeID, routeIndex))
        if options.keepAttrs:
            objects.sort()
        for depart, vehID, attrs, routeID, routeIndex in objects:
            if routeID is not None:
                fullRouteID = "%s%s%s" % (options.prefix, intervalPrefix, routeID)
                if options.pedestrians:
                    outf.write('    <person id="%s" depart="%.2f"%s>\n' % (
                        vehID, depart, options.vehattrs))
                    outf.write('        <walk route="%s"/>\n' % fullRouteID)
                    outf.write('    </person>\n')
                else:
                    outf.write('    <vehicle id="%s" depart="%.2f" route="%s"%s/>\n' % (
                        vehID, depart, fullRouteID, attrs))
            else:
                if options.pedestrians:
                    outf.write('    <person id="%s" depart="%.2f"%s>\n' % (
                        vehID, depart, options.vehattrs))
                    outf.write('        <walk edges="%s"/>\n' % ' '.join(routes.unique[routeIndex]))
                    outf.write('    </person>\n')
                else:
                    outf.write('    <vehicle id="%s" depart="%.2f"%s>\n' % (
                        vehID, depart, attrs))
                    routes.write(outf, None, None, routeIndex, None)
                    outf.write('    </vehicle>\n')
    else:
        if options.writeRouteDist:
            totalCount = sum(routeCounts)
            probability = totalCount / (end - begin)
            fBegin = begin
            if options.writeFlows == "number":
                # don't always start at the interval begin
                fBegin += rng.uniform(0, 1 / probability)
            flowID = options.prefix + intervalPrefix + options.writeRouteDist
            if options.writeFlows == "poisson":
                repeat = 'period="exp(%.4f)"' % probability
            elif options.writeFlows == "number" or probability > 1.00004:
                repeat = 'number="%s"' % totalCount
                if options.writeFlows == "probability":
                    sys.stderr.write("Warning: could not write flow %s with probability %.5f\n" %
                                     (flowID, probability))
            else:
                repeat = 'probability="%.4f"' % probability
            outf.write('    <flow id="%s" begin="%.2f" end="%.2f" %s route="%s"%s/>\n' % (
                flowID, fBegin, end, repeat,
                options.writeRouteDist, options.vehattrs))
        else:
            # ensure flows are sorted
            flows = []
            for routeIndex in sorted(set(usedRoutes)):
                outf2 = StringIO()
                probability = routeCounts[routeIndex] / (end - begin)
                fBegin = begin
                fEnd = end
                if options.writeFlows == "number":
                    # don't always start at the interval begin
                    fBegin += rng.uniform(0, 1 / probability)
                flowID = "%s%s%s" % (options.prefix, intervalPrefix, routeIndex)
                if options.writeFlows == "poisson":
                    repeat = 'period="exp(%.4f)"' % probability
                elif options.writeFlows == "number" or probability > 1.00004:
                    repeat = 'number="%s"' % routeCounts[routeIndex]
                    if options.writeFlows == "probability":
                        sys.stderr.write("Warning: could not write flow %s with probability %.5f\n" % (
                            flowID, probability))
                else:
                    repeat = 'probability="%.4f"' % probability
                if options.writeRouteIDs:
                    if options.pedestrians:
                        outf2.write('    <personFlow id="%s" begin="%.2f" end="%.2f" %s%s>\n' % (
                            flowID, fBegin, fEnd, repeat, options.vehattrs))
                        outf2.write('        <walk route="%s%s%s"/>\n' % (
                            options.prefix, intervalPrefix, routeIndex))
                        outf2.write('    </personFlow>\n')
                    else:
                        outf2.write('    <flow id="%s" begin="%.2f" end="%.2f" %s route="%s%s%s"%s/>\n' % (
                            flowID, fBegin, fEnd, repeat,
                            options.prefix, intervalPrefix, routeIndex, options.vehattrs))
                else:
                    if options.pedestrians:
                        outf2.write('    <personFlow id="%s" begin="%.2f" end="%.2f" %s%s>\n' % (
                            flowID, fBegin, fEnd, repeat, options.vehattrs))
                        outf2.write('        <walk edges="%s"/>\n' % ' '.join(routes.unique[routeIndex]))
                        outf2.write('    </personFlow>\n')
                    else:
                        outf2.write('    <flow id="%s" begin="%.2f" end="%.2f" %s%s>\n' % (
                            flowID, fBegin, fEnd, repeat, options.vehattrs))
                        routes.write(outf2, None, None, routeIndex, None)
                        outf2.write('    </flow>\n')
                # secondary sort by routeIndex so we don't have to compare stringIO
                flows.append((fBegin, routeIndex, outf2))
            flows.sort()
            for fBegin, index, outf2 in flows:
                outf.write(outf2.getvalue())
    return usedRoutes


def writeMismatch(options, mismatchf, countData, begin, end):
    mismatchf.write('    <interval id="deficit" begin="%s" end="%s">\n' % (begin, end))
    hourFraction = getHourFraction(options, begin, end)
    for cd in countData:
        if cd.isMax:
            continue
        geh = None if cd.isRatio else sumolib.miscutils.geh(
            cd.origCount / hourFraction, (cd.origCount - cd.count) / hourFraction)
        if len(cd.edgeTuple) == 1:
            mismatchf.write('        <edge id="%s" measuredCount="%s" deficit="%s" GEH="%.2f"/>\n' % (
                cd.edgeTuple[0], cd.origCount, cd.count, geh))
        else:
            tag = 'tazRelation' if cd.isTaz else 'edgeRelation'
            orig = cd.edgeTuple[0]
            dest = cd.edgeTuple[-1]
            via = ""
            if len(cd.edgeTuple) > 2:
                via = ' via="%s"' % ' '.join(cd.edgeTuple[1:-1])
            relationPrefix = '        <%s from="%s" to="%s"%s ' % (tag, orig, dest, via)
            if cd.isRatio:
                deficit = setPrecision("%.2f",  options.precision) % (cd.assignedProbability() - cd.origCount)
                mismatchf.write('%smeasuredProbability="%s" deficit="%s" totalAssignedFromCount="%s"/>\n'
                                % (relationPrefix, cd.origCount, deficit, cd.getSiblingCount()))
            else:
                mismatchf.write('%smeasuredCount="%s" deficit="%s" GEH="%.2f"/>\n'
                                % (relationPrefix, cd.origCount, cd.count, geh))
    mismatchf.write('    </interval>\n')


def main(options):
    rng = np.random.RandomState(options.seed)

    if getattr(options, "hasNetConstraints", False):
        initNetConstraints(options)

    with Benchmarker(options.verboseTiming, "Loading routes"):
        routes = Routes(options.routeFiles, options.keepStops, rng)

    intervals = getIntervals(options)
    if len(intervals) == 0:
        print("Error: no intervals loaded", file=sys.stderr)
        sys.exit()

    # preliminary integrity check for the whole time range
    b = intervals[0][0]
    e = intervals[-1][1]
    options.singleInterval = len(intervals) == 1
    options.totalEnd = e
    with Benchmarker(options.verboseTiming, "Loading counts"):
        countData = parseCounts(options, routes, b, e, True, 1.0)
    routeUsage = getRouteUsage(routes, countData)
    countedUsage = getCountedUsage(routeUsage, countData)

    for cd in countData:
        if not cd.isMax and cd.count > 0 and not cd.routeSet:
            msg = ""
            if cd.isOrigin and cd.isDest:
                msg = "start at edge '%s' and end at edge '%s'" % (cd.edgeTuple[0], cd.edgeTuple[-1])
            elif cd.isOrigin:
                msg = "start at edge '%s'" % cd.edgeTuple[0]
            elif cd.isDest:
                msg = "end at edge '%s'" % cd.edgeTuple[-1]
            elif len(cd.edgeTuple) > 1:
                msg = "pass edges '%s'" % ' '.join(cd.edgeTuple)
            else:
                msg = "pass edge '%s'" % ' '.join(cd.edgeTuple)
            print("Warning: no routes %s (count %s)" % (msg, cd.count), file=sys.stderr)

    if options.verbose:
        print("Loaded %s routes (%s distinct)" % (len(routes.all), routes.number))
        if options.weighted:
            print("Loaded probability for %s routes" % routes.withProb)
        if options.verboseHistogram:
            edgeCount = sumolib.miscutils.Statistics("route edge count", histogram=True)
            detectorCount = sumolib.miscutils.Statistics("route detector count", histogram=True)
            for i, edges in enumerate(routes.unique):
                edgeCount.add(len(edges), i)
                detectorCount.add(len(countedUsage[i]), i)
            print("input %s" % edgeCount)
            print("input %s" % detectorCount)

    mismatchf = None
    if options.mismatchOut:
        mismatchf = open(options.mismatchOut, 'w')
        sumolib.writeXMLHeader(mismatchf, "$Id$", options=options)  # noqa
        mismatchf.write('<data>\n')

    if options.totalCount:
        initTotalCounts(options, routes, intervals, b, e)

    underflowSummary = sumolib.miscutils.Statistics("avg interval underflow")
    overflowSummary = sumolib.miscutils.Statistics("avg interval overflow")
    gehSummary = sumolib.miscutils.Statistics("avg interval GEH%")
    ratioSummary = sumolib.miscutils.Statistics("avg interval ratio mismatch%")
    inputCountSummary = sumolib.miscutils.Statistics("avg interval input count")
    usedRoutesSummary = sumolib.miscutils.Statistics("avg interval written vehs")

    with open(options.out, 'w') as outf, Benchmarker(options.verboseTiming, "Sampling all intervals"):
        sumolib.writeXMLHeader(outf, root="routes", options=options)
        if options.keepAttrs:
            for vType in routes.vTypes:
                outf.write(vType.toXML(' ' * 4))
        if options.threads > 1:
            # call the multiprocessing function
            results = multi_process(options.threads, intervals,
                                    _solveIntervalMP, outf, mismatchf, options=options, routes=routes)
            # handle the uFlow, oFlow and GEH
            for _, result in results:
                for i, begin in enumerate(result[0]):
                    underflowSummary.add(result[1][i], begin)
                    overflowSummary.add(result[2][i], begin)
                    gehSummary.add(result[3][i], begin)
                    if result[4][i] is not None:
                        ratioSummary.add(result[4][i], begin)
                    inputCountSummary.add(result[5][i], begin)
                    usedRoutesSummary.add(sum(result[6][i]), begin)
        else:
            for i, (begin, end, scale) in enumerate(intervals):
                intervalPrefix = "" if len(intervals) == 1 else "%s_" % int(begin)
                intervalCount = options.totalCount[i] if options.totalCount else None
                uFlow, oFlow, gehOK, ratioPerc, inputCount, usedRoutes, _ = solveInterval(
                    options, routes, begin, end, intervalPrefix, outf, mismatchf, rng, intervalCount, scale)
                underflowSummary.add(uFlow, begin)
                overflowSummary.add(oFlow, begin)
                gehSummary.add(gehOK, begin)
                if ratioPerc is not None:
                    ratioSummary.add(ratioPerc, begin)
                inputCountSummary.add(inputCount, begin)
                usedRoutesSummary.add(sum(usedRoutes), begin)
        outf.write('</routes>\n')

    if options.mismatchOut:
        mismatchf.write('</data>\n')
        mismatchf.close()

    if len(intervals) > 1:
        print(inputCountSummary)
        print(usedRoutesSummary)
        print(underflowSummary)
        print(overflowSummary)
        print(gehSummary)
        if ratioSummary.count() > 0:
            print(ratioSummary)


if __name__ == "__main__":
    main(get_options())
