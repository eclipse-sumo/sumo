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

# @file    randomTrips.py
# @author  Daniel Krajzewicz
# @author  Jakob Erdmann
# @author  Michael Behrisch
# @date    2010-03-06


from __future__ import print_function
from __future__ import absolute_import

import os
import sys
import random
import bisect
import subprocess
import tempfile
from collections import defaultdict
import math
from xml.dom import minidom
from xml.etree import ElementTree

if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa
from sumolib.miscutils import euclidean, parseTime, intIfPossible, openz  # noqa
from sumolib.geomhelper import naviDegree, minAngleDegreeDiff  # noqa
from sumolib.net.lane import is_vehicle_class  # noqa

DUAROUTER = sumolib.checkBinary('duarouter')
MAROUTER = sumolib.checkBinary('marouter')

SOURCE_SUFFIX = ".src.xml"
DEST_SUFFIX = ".dst.xml"
VIA_SUFFIX = ".via.xml"

MAXIMIZE_FACTOR = "max"


def get_options(args=None):
    op = sumolib.options.ArgumentParser(description="Generate trips between random locations",
                                        allowed_programs=['duarouter', 'marouter'])
    # input
    op.add_argument("-n", "--net-file", category="input", dest="netfile", required=True, type=op.net_file,
                    help="define the net file (mandatory)")
    op.add_argument("-a", "--additional-files", category="input", dest="additional", type=op.additional_file_list,
                    help="define additional files to be loaded by the router")
    op.add_argument("--weights-prefix", category="input", dest="weightsprefix", type=op.file,
                    help="loads probabilities for being source, destination and via-edge from the files named " +
                    "'prefix'.src.xml, 'prefix'.dst.xml and 'prefix'.via.xml")
    op.add_argument("--edge-type-file", category="input", dest="typeFactorFile",
                    help="Load a file that defines probability factors for specific edge types (each line with 'TYPE FLOAT')")  # noqa
    op.add_argument("--edge-type-probability-file", category="input", dest="typeProbabilityFile", type=op.file,
                    help="load target endpoint probabilities by routing type (each line with 'TYPE PROBABILITY')")
    # output
    op.add_argument("-o", "--output-trip-file", category="output", dest="tripfile", type=op.route_file,
                    default="trips.trips.xml",
                    help="define the output trip filename")
    op.add_argument("-r", "--route-file", category="output", dest="routefile", type=op.route_file,
                    help="generates route file with duarouter")
    op.add_argument("--vtype-output", category="output", dest="vtypeout", type=op.file,
                    help="Store generated vehicle types in a separate file")
    op.add_argument("--weights-output-prefix", category="output", dest="weights_outprefix", type=op.file,
                    help="generates weights files for visualisation")
    op.add_argument("--error-log", category="output", dest="errorlog", type=op.file,
                    help="record routing errors")
    # persons
    op.add_argument("--persons", "--pedestrians", "--persontrips", category="persons",
                    action="store_true", default=False,
                    help="create a person file with person trips instead of vehicle trips")
    op.add_argument("--personrides", category="persons",
                    help="create a person file with rides using STR as lines attribute")
    op.add_argument("--persontrip.modes", category="persons", dest="modes",
                    help="Use any comma-separated combination of 'bicycle', 'car', 'public' and 'taxi'")
    op.add_argument("--persontrip.transfer.car-walk", category="persons", dest="carWalkMode",
                    help="Where are mode changes from car to walking allowed " +
                    "(possible values: 'ptStops', 'allJunctions' and combinations)")
    op.add_argument("--persontrip.walkfactor", category="persons", dest="walkfactor", metavar="FLOAT", type=float,
                    help="Use FLOAT as a factor on pedestrian maximum speed during intermodal routing")
    op.add_argument("--persontrip.walk-opposite-factor", category="persons", dest="walkoppositefactor",
                    metavar="FLOAT", type=float,
                    help="Use FLOAT as a factor on pedestrian maximum speed against vehicle traffic direction")
    op.add_argument("--from-stops", category="persons", dest="fromStops",
                    help="Create trips that start at stopping places of the indicated type(s). i.e. 'busStop'")
    op.add_argument("--to-stops", category="persons", dest="toStops",
                    help="Create trips that end at stopping places of the indicated type(s). i.e. 'busStop'")
    # attributes
    op.add_argument("--prefix", category="attributes", dest="tripprefix", default="",
                    help="prefix for the trip ids")
    op.add_argument("-t", "--trip-attributes", category="attributes", dest="tripattrs", default="",
                    help="additional trip attributes. When generating pedestrians, attributes for " +
                    "'person' and 'walk' are supported.")
    op.add_argument("--fringe-start-attributes", category="attributes", dest="fringeattrs", default="",
                    help="additional trip attributes when starting on a fringe.")
    op.add_argument("--vehicle-class",
                    help="The vehicle class assigned to the generated trips (adds a standard vType definition " +
                    "to the output file).")
    op.add_argument("--random-departpos", category="attributes", dest="randomDepartPos", action="store_true",
                    default=False, help="Randomly choose a position on the starting edge of the trip")
    op.add_argument("--random-arrivalpos", category="attributes", dest="randomArrivalPos", action="store_true",
                    default=False, help="Randomly choose a position on the ending edge of the trip")
    op.add_argument("--junction-taz", category="attributes", dest="junctionTaz", action="store_true", default=False,
                    help="Write trips with fromJunction and toJunction")
    # weights
    op.add_argument("-l", "--length", category="weights", action="store_true", default=False,
                    help="weight edge probability by length")
    op.add_argument("-L", "--lanes", category="weights", action="store_true", default=False,
                    help="weight edge probability by number of lanes")
    op.add_argument("--edge-param", category="weights", dest="edgeParam",
                    help="use the given edge parameter as factor for edge")
    op.add_argument("--speed-exponent", category="weights", dest="speed_exponent", metavar="FLOAT", type=float,
                    default=0.0, help="weight edge probability by speed^'FLOAT' (default 0)")
    op.add_argument("--fringe-speed-exponent", category="weights", dest="fringe_speed_exponent", metavar="FLOAT",
                    help="weight fringe edge probability by speed^'FLOAT' (default: speed exponent)")
    op.add_argument("--angle", category="weights", dest="angle", default=90.0, type=float,
                    help="weight edge probability by angle [0-360] relative to the network center")
    op.add_argument("--angle-factor", category="weights", dest="angle_weight", default=1.0, type=float,
                    help="maximum weight factor for angle")
    op.add_argument("--random-factor", category="weights", dest="randomFactor", default=1.0, type=float,
                    help="edge weights are dynamically disturbed by a random factor drawn uniformly from [1,FLOAT]")
    op.add_argument("--fringe-factor", category="weights", dest="fringe_factor", default="1.0",
                    help="multiply weight of fringe edges by 'FLOAT' (default 1)" +
                    " or set value 'max' to force all traffic to start/end at the fringe.")
    op.add_argument("--fringe-probability", category="weights", type=float,
                    help="Set the fringe sampling probability for departures and arrivals (0 to 1)")
    op.add_argument("--fringe-threshold", category="weights", dest="fringe_threshold", default=0.0, type=float,
                    help="only consider edges with speed above 'FLOAT' as fringe edges (default 0)")
    op.add_argument("--allow-fringe", category="weights", dest="allow_fringe", action="store_true", default=False,
                    help="Allow departing on edges that leave the network and arriving on edges " +
                    "that enter the network (via turnarounds or as 1-edge trips")
    op.add_argument("--allow-fringe.min-length", category="weights", dest="allow_fringe_min_length", type=float,
                    help="Allow departing on edges that leave the network and arriving on edges " +
                    "that enter the network, if they have at least the given length")
    op.add_argument("--fringe-junctions", category="weights", action="store_true", dest="fringeJunctions",
                    default=False, help="Determine fringe edges based on junction attribute 'fringe'")
    op.add_argument("--edge-permission", "--vclass", category="weights",
                    help="only from and to edges which permit the given vehicle class")
    op.add_argument("--via-edge-types", category="weights", dest="viaEdgeTypes",
                    help="Set list of edge types that cannot be used for departure or arrival " +
                    "(unless being on the fringe)")
    op.add_argument("--allow-roundabouts", category="weights", dest="allowRoundabouts", action="store_true",
                    default=False, help="Permit trips that start or end inside a roundabout")
    # processing
    op.add_argument("-s", "--seed", default=42, type=int,
                    help="random seed")
    op.add_argument("--random", action="store_true", default=False,
                    help="use a random seed to initialize the random number generator")
    op.add_argument("--min-distance", dest="min_distance", metavar="FLOAT", default=0.0,
                    type=float, help="require start and end edges for each trip to be at least 'FLOAT' m apart")
    op.add_argument("--min-distance.fringe", dest="min_dist_fringe", metavar="FLOAT", type=float,
                    help="require start and end edges for each fringe to fringe trip to be at least 'FLOAT' m apart")
    op.add_argument("--max-distance", dest="max_distance", metavar="FLOAT", type=float,
                    help="require start and end edges for each trip to be at most 'FLOAT' m " +
                    "apart (default 0 which disables any checks)")
    op.add_argument("-i", "--intermediate", default=0, type=int,
                    help="generates the given number of intermediate way points")
    op.add_argument("--return-to-origin", dest="returnToOrigin", action="store_true", default=False,
                    help="end each trip on the opposite-direction edge of its source edge if available")
    op.add_argument("--jtrrouter", action="store_true", default=False,
                    help="Create flows without destination as input for jtrrouter")
    op.add_argument("--maxtries", default=100, type=int,
                    help="number of attemps for finding a trip which meets the distance constraints")
    op.add_argument("--remove-loops", dest="remove_loops", action="store_true", default=False,
                    help="Remove loops at route start and end")
    op.add_argument("--random-routing-factor", dest="randomRoutingFactor", default=1, type=float,
                    help="Edge weights for routing are dynamically disturbed "
                    "by a random factor drawn uniformly from [1,FLOAT)")
    op.add_argument("--marouter", default=False, action="store_true",
                    help="Compute routes with marouter instead of duarouter")
    op.add_argument("--validate", action="store_true",
                    help="Whether to produce trip output that is already checked for connectivity")
    op.add_argument("--no-validate", dest="validate", action="store_false")
    op.set_defaults(validate=True)
    op.add_argument("--threads", type=int,
                    help="Uses INT threads when validating trips (defaults to half the available CPUs")
    op.add_argument("--min-success-rate", dest="minSuccessRate", default=0.1, type=float,
                    help="Minimum ratio of valid trips to retry sampling if some trips are invalid")
    op.add_argument("-v", "--verbose", action="store_true", default=False,
                    help="tell me what you are doing")
    # flow
    op.add_argument("-b", "--begin", category="flow", default=0, type=op.time,
                    help="begin time")
    op.add_argument("-e", "--end", category="flow", default=3600, type=op.time,
                    help="end time (default 3600)")
    group = op.add_mutually_exclusive_group()
    group.add_argument("-p", "--period", nargs="+", metavar="FLOAT", category="flow",
                       action=sumolib.options.SplitAction,
                       help="Generate vehicles with equidistant departure times and period=FLOAT (default 1.0). " +
                       "If option --binomial is used, the expected arrival rate is set to 1/period.")
    group.add_argument("--insertion-rate", dest="insertionRate", nargs="+", metavar="FLOAT", category="flow",
                       action=sumolib.options.SplitAction,
                       help="How many vehicles arrive in the simulation per hour (alternative to the period option).")
    group.add_argument("--insertion-density", dest="insertionDensity", nargs="+", metavar="FLOAT", category="flow",
                       action=sumolib.options.SplitAction,
                       help="How many vehicles arrive in the simulation per hour per kilometer of road " +
                       "(alternative to the period option).")
    op.add_argument("--flows", category="flow", default=0, type=int,
                    help="generates INT flows that together output vehicles with the specified period")
    op.add_argument("--poisson", default=False, action="store_true",
                    help="Flows will use poisson distributed departures")
    op.add_argument("--random-depart", category="flow", action="store_true", dest="randomDepart", default=False,
                    help="Distribute departures randomly between begin and end")
    op.add_argument("--binomial",  category="flow", metavar="N", type=int,
                    help="If this is set, the number of departures per second will be drawn from a binomial " +
                    "distribution with n=N and p=PERIOD/N where PERIOD is the argument given to --period")

    options = op.parse_args(args=args)
    if options.returnToOrigin and options.intermediate < 1:
        raise ValueError("Option --return-to-origin must be used with option --intermediate.")
    if options.returnToOrigin and options.jtrrouter:
        raise ValueError("Option --return-to-origin cannot be used with option --jtrrouter.")
    if options.edge_permission and not is_vehicle_class(options.edge_permission):
        raise ValueError("The string '%s' doesn't correspond to a legit vehicle class." % options.edge_permission)

    if options.personrides:
        options.persons = True

    if options.edge_permission is None:
        if options.vehicle_class:
            options.edge_permission = options.vehicle_class
        else:
            options.edge_permission = 'pedestrian' if options.persons else 'passenger'

    if options.period is None and options.insertionRate is None and options.insertionDensity is None:
        options.period = [1.]

    options.net = sumolib.net.readNet(options.netfile)
    if options.insertionDensity:
        # Compute length of the network
        length = 0.  # In meters
        for edge in options.net.getEdges():
            if edge.allows(options.edge_permission):
                length += edge.getLaneNumber() * edge.getLength()
        if length == 0:
            raise ValueError("No valid edges for computing insertion-density")

        options.insertionRate = [density * (length / 1000.0) for density in options.insertionDensity]

    if options.insertionRate:
        options.period = [3600.0 / rate if rate != 0.0 else 0.0 for rate in options.insertionRate]

    if options.period:
        if any([period < 0 for period in options.period]):
            raise ValueError("Period / insertionRate must be non-negative.")
        options.period = list(map(intIfPossible, options.period))
        if options.binomial:
            for p in options.period:
                if p != 0.0 and 1.0 / p / options.binomial >= 1:
                    print("Warning: Option --binomial %s is too low for insertion period %s." % (options.binomial, p)
                          + " Insertions will not be randomized.", file=sys.stderr)

    if options.jtrrouter and options.flows <= 0:
        raise ValueError("Option --jtrrouter must be used with option --flows.")

    if options.vehicle_class:
        if not is_vehicle_class(options.vehicle_class):
            raise ValueError("The string '%s' doesn't correspond to a legit vehicle class." % options.vehicle_class)

        if options.tripprefix:
            options.vtypeID = "%s_%s" % (options.tripprefix, options.vehicle_class)
        else:
            options.vtypeID = options.vehicle_class

        if 'type=' in options.tripattrs:
            raise ValueError("Trip-attribute 'type' cannot be used together with option --vehicle-class.")

    if options.randomDepartPos:
        if 'departPos' in options.tripattrs:
            raise ValueError("Trip-attribute 'departPos' cannot be used together with option --random-departpos.")

    if options.randomArrivalPos:
        if 'arrivalPos' in options.tripattrs:
            raise ValueError("Trip-attribute 'arrivalPos' cannot be used together with option --random-arrivalpos.")

    if options.weightsprefix:
        weight_files = [options.weightsprefix + s for s in (SOURCE_SUFFIX, DEST_SUFFIX, VIA_SUFFIX)]
        if not any([os.path.isfile(w) for w in weight_files]):
            raise ValueError("None of the weight files '%s' exists." % "', '".join(weight_files))

    if options.randomFactor < 1:
        raise ValueError("Option --random-factor requires a value >= 1.")

    if options.fromStops or options.toStops:
        options.edgeFromStops, options.edgeToStops = loadStops(options)

    if options.viaEdgeTypes:
        options.viaEdgeTypes = options.viaEdgeTypes.split(',')
    if options.fringe_speed_exponent is None:
        options.fringe_speed_exponent = options.speed_exponent

    if options.fringe_factor.lower() == MAXIMIZE_FACTOR:
        options.fringe_factor = MAXIMIZE_FACTOR
    else:
        try:
            options.fringe_factor = float(options.fringe_factor)
            if options.fringe_factor < 0:
                raise ValueError("--fringe-factor argument may not be negative.")
        except ValueError:
            raise ValueError("--fringe-factor argument must be a float or 'max'.")

    if options.fringe_probability is not None and not 0 <= options.fringe_probability <= 1:
        raise ValueError("--fringe-probability requires a value between 0 and 1.")

    options.typeFactors = defaultdict(lambda: 1.0)
    if options.typeFactorFile:
        with openz(options.typeFactorFile) as tff:
            for line in tff:
                typeID, factor = line.split()
                options.typeFactors[typeID] = float(factor)

    options.typeProbabilities = (read_type_probabilities(options.typeProbabilityFile)
                                 if options.typeProbabilityFile else None)

    if options.modes is not None:
        if 'modes' in options.tripattrs:
            print("Warning: ignoring --persontrip.modes because modes are set in --trip-attributes", file=sys.stderr)
        else:
            options.tripattrs += ' modes="%s"' % options.modes.replace(",", " ")
    elif 'modes' in options.tripattrs:
        # signal that modes are wanted
        options.modes = True

    if options.threads is None and os.cpu_count() is not None:
        options.threads = os.cpu_count() // 2

    return options


def read_type_probabilities(filename):
    probabilities = {}
    try:
        with openz(filename) as stream:
            for lineno, line in enumerate(stream, 1):
                parts = line.split()
                if not parts or parts[0].startswith("#"):
                    continue
                if len(parts) != 2:
                    raise ValueError("%s:%s: expected TYPE PROBABILITY" % (filename, lineno))
                edge_type, value = parts
                if edge_type in probabilities:
                    raise ValueError("%s:%s: duplicate routing type '%s'" % (filename, lineno, edge_type))
                try:
                    probability = float(value)
                except ValueError:
                    raise ValueError("%s:%s: invalid probability '%s'" % (filename, lineno, value))
                if not 0 <= probability <= 1:
                    raise ValueError("%s:%s: probability for routing type '%s' must be between 0 and 1" % (
                        filename, lineno, edge_type))
                probabilities[edge_type] = probability
    except OSError as error:
        raise ValueError("cannot read --edge-type-probability-file: %s" % error)
    if not probabilities:
        raise ValueError("%s: expected at least one routing type probability" % filename)
    if math.fsum(probabilities.values()) > 1:
        raise ValueError("%s: routing type probabilities must sum to at most 1" % filename)
    return probabilities


class InvalidGenerator(Exception):
    pass


def loadStops(options):
    edgeFromStops = defaultdict(list)  # edge -> [(stopType1, stopID1), ...]
    edgeToStops = defaultdict(list)  # edge -> [(stopType1, stopID1), ...]
    if options.additional is None:
        print("Error: Option %s requires option --additional-files for loading infrastructure elements" %
              ("--from-stops" if options.fromStops else "--to-stops"), file=sys.stderr)
        sys.exit(1)
    stopTypes = []
    if options.fromStops:
        options.fromStops = options.fromStops.split(',')
        stopTypes += options.fromStops
    else:
        options.fromStops = []
    if options.toStops:
        options.toStops = options.toStops.split(',')
        stopTypes += options.toStops
    else:
        options.toStops = []
    stopTypes = list(set(stopTypes))
    typeCounts = defaultdict(lambda: 0)
    for additional in options.additional.split(','):
        for stop in sumolib.xml.parse(additional, stopTypes):
            edgeID = stop.lane.rsplit('_', 1)[0]
            if stop.name in options.fromStops:
                edgeFromStops[edgeID].append((stop.name, stop.id))
            if stop.name in options.toStops:
                edgeToStops[edgeID].append((stop.name, stop.id))
            typeCounts[stop.name] += 1

    if options.fromStops:
        available = sum([typeCounts[t] for t in options.fromStops])
        if available == 0:
            print("No stops of type%s '%s' were found in additional-files %s" % (
                ('' if len(options.fromStops) == 1 else 's'),
                options.fromStops[0], options.additional), file=sys.stderr)
            sys.exit(1)
    if options.toStops:
        available = sum([typeCounts[t] for t in options.toStops])
        if available == 0:
            print("No stops of type%s '%s' were found in additional-files %s" % (
                ('' if len(options.toStops) == 1 else 's'),
                options.toStops[0], options.additional), file=sys.stderr)
            sys.exit(1)
    return edgeFromStops, edgeToStops


# assigns a weight to each edge using weight_fun and then draws from a discrete
# distribution with these weights


class RandomEdgeGenerator:

    def __init__(self, net, weight_fun):
        self.net = net
        self.weight_fun = weight_fun
        self.cumulative_weights = []
        self.total_weight = 0
        for edge in self.net._edges:
            # print edge.getID(), weight_fun(edge)
            self.total_weight += weight_fun(edge)
            self.cumulative_weights.append(self.total_weight)
        if self.total_weight == 0:
            raise InvalidGenerator()

    def get(self):
        r = random.random() * self.total_weight
        index = bisect.bisect(self.cumulative_weights, r)
        return self.net._edges[index]

    def write_weights(self, fname, interval_id, begin, end):
        # normalize to [0,100]
        normalizer = 100.0 / max(1, max(map(self.weight_fun, self.net._edges)))
        weights = [(self.weight_fun(e) * normalizer, e.getID()) for e in self.net.getEdges()]
        weights.sort(reverse=True)
        total = sum([w for w, e in weights])
        with openz(fname, 'w+') as f:
            f.write('<edgedata>\n')
            f.write('    <interval id="%s" begin="%s" end="%s" totalWeight="%0.2f">\n' % (
                interval_id, begin, end, total))
            for weight, edgeID in weights:
                f.write('        <edge id="%s" value="%0.2f"/>\n' %
                        (edgeID, weight))
            f.write('    </interval>\n')
            f.write('</edgedata>\n')


class RandomTripGenerator:

    def __init__(self, source_generator, sink_generator, via_generator, intermediate, pedestrians, return_to_origin):
        self.source_generator = source_generator
        self.sink_generator = sink_generator
        self.via_generator = via_generator
        self.intermediate = intermediate
        self.pedestrians = pedestrians
        self.return_to_origin = return_to_origin

    def get_return_edge(self, source_edge):
        for edge in source_edge.getFromNode().getIncoming():
            if edge.getFromNode() == source_edge.getToNode():
                return edge
        return source_edge

    def get_trip(self, min_distance, max_distance, maxtries=100, junctionTaz=False, min_dist_fringe=None):
        for min_dist in [min_distance, min_dist_fringe]:
            if min_dist is None:
                break
            for _ in range(maxtries):
                source_edge = self.source_generator.get()
                intermediate = [self.via_generator.get() for __ in range(self.intermediate)]
                sink_edge = self.get_return_edge(source_edge) if self.return_to_origin else self.sink_generator.get()
                is_fringe2fringe = source_edge.is_fringe() and sink_edge.is_fringe() and not intermediate
                if min_dist == min_dist_fringe and not is_fringe2fringe:
                    continue
                if self.pedestrians:
                    destCoord = sink_edge.getFromNode().getCoord()
                else:
                    destCoord = sink_edge.getToNode().getCoord()
                coords = ([source_edge.getFromNode().getCoord()] +
                          [e.getFromNode().getCoord() for e in intermediate] +
                          [destCoord])
                distance = sum([euclidean(p, q)
                                for p, q in zip(coords[:-1], coords[1:])])
                if (distance >= min_dist
                        and (not junctionTaz or source_edge.getFromNode() != sink_edge.getToNode())
                        and (max_distance is None or distance < max_distance)):
                    return source_edge, sink_edge, intermediate
        raise Exception("Warning: no trip found after %s tries" % maxtries)


class CachedTripGenerator:

    def __init__(self, cache):
        self._cache = cache
        self._nCalled = 0

    def get_trip(self, min_distance, max_distance, maxtries=100, junctionTaz=False, min_dist_fringe=None):
        result = self._cache[self._nCalled % len(self._cache)]
        self._nCalled += 1
        return result


def is_weighted_fringe(edge, connections, options):
    return (edge.getSpeed() > options.fringe_threshold and
            edge.is_fringe(connections, checkJunctions=options.fringeJunctions))


def get_prob_fun(options, fringe_bonus, fringe_forbidden, max_length):
    # fringe_bonus None generates intermediate way points
    randomProbs = defaultdict(lambda: 1)
    if options.randomFactor != 1:
        for edge in options.net.getEdges():
            randomProbs[edge.getID()] = random.uniform(1, options.randomFactor)

    roundabouts = set()
    if not options.allowRoundabouts:
        for roundabout in options.net.getRoundabouts():
            roundabouts.update(roundabout.getEdges())

    stopDict = None
    if options.fromStops and fringe_bonus == "_incoming":
        stopDict = options.edgeFromStops
    elif options.toStops and fringe_bonus == "_outgoing":
        stopDict = options.edgeToStops

    def edge_probability(edge):
        bonus_connections = None if fringe_bonus is None else getattr(edge, fringe_bonus)
        forbidden_connections = None if fringe_forbidden is None else getattr(edge, fringe_forbidden)
        if options.edge_permission and not edge.allows(options.edge_permission) and not stopDict:
            return 0  # not allowed
        if fringe_bonus is None and edge.is_fringe() and not options.persons:
            return 0  # not suitable as intermediate way point
        if (fringe_forbidden is not None and
                edge.is_fringe(forbidden_connections) and
                not options.persons and
                (options.allow_fringe_min_length is None or edge.getLength() < options.allow_fringe_min_length)):
            return 0  # the wrong kind of fringe
        if (fringe_bonus is not None and options.viaEdgeTypes is not None and
                not edge.is_fringe(bonus_connections, checkJunctions=options.fringeJunctions) and
                edge.getType() in options.viaEdgeTypes):
            return 0  # the wrong type of edge (only allows depart and arrival on the fringe)
        if fringe_bonus is not None and edge.getID() in roundabouts:
            return 0  # traffic typically does not start/end inside a roundabout
        prob = randomProbs[edge.getID()]
        if stopDict:
            prob *= len(stopDict[edge.getID()])
        if options.length:
            if (options.fringe_factor != 1.0 and fringe_bonus is not None and
                    edge.is_fringe(bonus_connections, checkJunctions=options.fringeJunctions)):
                # short fringe edges should not suffer a penalty
                prob *= max_length
            else:
                prob *= edge.getLength()
        if options.lanes:
            prob *= edge.getLaneNumber()
        if edge.is_fringe(bonus_connections, checkJunctions=options.fringeJunctions):
            prob *= (edge.getSpeed() ** options.fringe_speed_exponent)
        else:
            prob *= (edge.getSpeed() ** options.speed_exponent)
        if options.fringe_factor != 1.0 and fringe_bonus is not None:
            isFringe = is_weighted_fringe(edge, bonus_connections, options)
            if isFringe and options.fringe_factor != MAXIMIZE_FACTOR:
                prob *= options.fringe_factor
            elif not isFringe and options.fringe_factor == MAXIMIZE_FACTOR:
                prob = 0
        if options.edgeParam is not None:
            prob *= float(edge.getParam(options.edgeParam, 1.0))
        if options.angle_weight != 1.0 and fringe_bonus is not None:
            xmin, ymin, xmax, ymax = edge.getBoundingBox()
            ex, ey = ((xmin + xmax) / 2, (ymin + ymax) / 2)
            nx, ny = options.angle_center
            edgeAngle = naviDegree(math.atan2(ey - ny, ex - nx))
            angleDiff = minAngleDegreeDiff(options.angle, edgeAngle)
            # print("e=%s nc=%s ec=%s ea=%s a=%s ad=%s" % (
            #    edge.getID(), options.angle_center, (ex,ey), edgeAngle,
            #    options.angle, angleDiff))
            # relDist = 2 * euclidean((ex, ey), options.angle_center) / max(xmax - xmin, ymax - ymin)
            # prob *= (relDist * (options.angle_weight - 1) + 1)
            if fringe_bonus == "_incoming":
                # source edge
                prob *= (angleDiff * (options.angle_weight - 1) + 1)
            else:
                prob *= ((180 - angleDiff) * (options.angle_weight - 1) + 1)
        prob *= options.typeFactors[edge.getRoutingType()]

        return prob
    return edge_probability


class LoadedProps:

    def __init__(self, fname):
        self.weights = defaultdict(lambda: 0)
        for edge in sumolib.xml.parse_fast(fname, 'edge', ['id', 'value']):
            self.weights[edge.id] = float(edge.value)

    def __call__(self, edge):
        return self.weights[edge.getID()]


def normalize_fringe_weights(net, weight_fun, options, connections, endpoint):
    interior = {}
    fringe = {}
    for edge in net.getEdges():
        weight = weight_fun(edge)
        if not math.isfinite(weight) or weight < 0:
            raise InvalidGenerator("invalid weight for %s edge '%s' with --fringe-probability" % (
                endpoint, edge.getID()))
        group = fringe if is_weighted_fringe(edge, getattr(edge, connections), options) else interior
        group[edge] = weight

    normalized = {}
    probability = options.fringe_probability
    for name, weights, share in (("fringe", fringe, probability), ("interior", interior, 1 - probability)):
        if share > 0:
            total = math.fsum(weights.values())
            if total == 0:
                raise InvalidGenerator("--fringe-probability %s requires positive %s weight for %ss" % (
                    probability, name, endpoint))
            normalized.update((edge, weight / total * share) for edge, weight in weights.items())
    return lambda edge: normalized.get(edge, 0.)


def adjust_type_fringe_probability(type_shares, weights, shares, probability, endpoint):
    mixed = [edge_type for edge_type in shares if all(weights[edge_type])]
    min_fringe = math.fsum(type_shares[edge_type] for edge_type in shares if not weights[edge_type][0])
    max_fringe = math.fsum(type_shares[edge_type] for edge_type in shares if weights[edge_type][1])
    fixed_interior = any(not weights[edge_type][1] for edge_type in shares)
    # Allow round-off in the sums of requested probabilities at the feasible boundaries.
    tolerance = 4 * sys.float_info.epsilon
    if ((probability < min_fringe and not math.isclose(probability, min_fringe, rel_tol=tolerance)) or
            (probability > max_fringe and not math.isclose(probability, max_fringe, rel_tol=tolerance)) or
            (probability == 1 and fixed_interior)):
        raise InvalidGenerator("--fringe-probability %s is incompatible with routing type probabilities for %ss "
                               "(feasible fringe share %.15g to %.15g)" % (
                                   probability, endpoint, min_fringe, max_fringe))

    if probability <= min_fringe:
        donor, remaining = 1, 0.
    elif probability >= max_fringe:
        donor, remaining = 0, 0.
    else:
        current_fringe = math.fsum(cell_shares[1] for cell_shares in shares.values())
        if probability == current_fringe:
            return
        if probability > current_fringe:
            donor, remaining = 0, max_fringe - probability
        else:
            donor, remaining = 1, probability - min_fringe
    movable = math.fsum(shares[edge_type][donor] for edge_type in mixed)
    if movable > 0:
        # Keep the same fraction of the donor mass in each mixed type.
        fraction = max(0., min(1., remaining / movable))
        for edge_type in mixed:
            shares[edge_type][donor] *= fraction
            shares[edge_type][1 - donor] = type_shares[edge_type] - shares[edge_type][donor]


def normalize_type_weights(net, weight_fun, options, connections, endpoint):
    type_shares = dict(options.typeProbabilities)
    type_shares[None] = 1 - math.fsum(type_shares.values())
    weights = defaultdict(lambda: ([], []))
    for edge in net.getEdges():
        weight = weight_fun(edge)
        if not math.isfinite(weight) or weight < 0:
            raise InvalidGenerator("invalid weight for %s edge '%s' with --edge-type-probability-file" % (
                endpoint, edge.getID()))
        edge_type = edge.getRoutingType()
        group = edge_type if edge_type in type_shares else None
        if weight > 0 and type_shares[group] > 0:
            fringe = options.fringe_probability is not None and is_weighted_fringe(
                edge, getattr(edge, connections), options)
            weights[group][fringe].append((edge, weight))

    shares = {}
    for edge_type, share in type_shares.items():
        if share > 0:
            cells = weights[edge_type]
            peak = max((weight for cell in cells for _, weight in cell), default=0.)
            if peak == 0:
                group = "unlisted routing types" if edge_type is None else "routing type '%s'" % edge_type
                raise InvalidGenerator("--edge-type-probability-file requires positive %s weight for %s" % (
                    endpoint, group))
            totals = [math.fsum(weight / peak for _, weight in cell) for cell in cells]
            total = math.fsum(totals)
            shares[edge_type] = [share * (mass / total) for mass in totals]

    if options.fringe_probability is not None:
        adjust_type_fringe_probability(type_shares, weights, shares, options.fringe_probability, endpoint)

    normalized = {}
    for edge_type, cell_shares in shares.items():
        for cell, share in zip(weights[edge_type], cell_shares):
            if share > 0:
                peak = max(weight for _, weight in cell)
                total = math.fsum(weight / peak for _, weight in cell)
                normalized.update((edge, ((weight / peak) / total) * share) for edge, weight in cell)
    return lambda edge: normalized.get(edge, 0.)


def buildTripGenerator(net, options):
    try:
        max_length = 0
        for edge in net.getEdges():
            if not edge.is_fringe():
                max_length = max(max_length, edge.getLength())
        forbidden_source_fringe = None if options.allow_fringe else "_outgoing"
        forbidden_sink_fringe = None if options.allow_fringe else "_incoming"
        source_weight_fun = get_prob_fun(options, "_incoming", forbidden_source_fringe, max_length)
        sink_weight_fun = get_prob_fun(options, "_outgoing", forbidden_sink_fringe, max_length)
        if options.weightsprefix:
            if os.path.isfile(options.weightsprefix + SOURCE_SUFFIX):
                source_weight_fun = LoadedProps(options.weightsprefix + SOURCE_SUFFIX)
            if os.path.isfile(options.weightsprefix + DEST_SUFFIX):
                sink_weight_fun = LoadedProps(options.weightsprefix + DEST_SUFFIX)

        if options.typeProbabilities is not None:
            source_weight_fun = normalize_type_weights(net, source_weight_fun, options, "_incoming", "departure")
        elif options.fringe_probability is not None:
            source_weight_fun = normalize_fringe_weights(net, source_weight_fun, options, "_incoming", "departure")
        source_generator = RandomEdgeGenerator(net, source_weight_fun)
        sink_generator = None
        if not options.returnToOrigin or options.weights_outprefix:
            if options.typeProbabilities is not None:
                sink_weight_fun = normalize_type_weights(net, sink_weight_fun, options, "_outgoing", "arrival")
            elif options.fringe_probability is not None:
                sink_weight_fun = normalize_fringe_weights(net, sink_weight_fun, options, "_outgoing", "arrival")
            sink_generator = RandomEdgeGenerator(net, sink_weight_fun)
    except InvalidGenerator as error:
        message = str(error) or "no valid edges for generating source or destination. Try using option --allow-fringe"
        print("Error: " + message, file=sys.stderr)
        return None

    try:
        via_generator = RandomEdgeGenerator(
            net, get_prob_fun(options, None, None, 1))
        if options.weightsprefix and os.path.isfile(options.weightsprefix + VIA_SUFFIX):
            via_generator = RandomEdgeGenerator(
                net, LoadedProps(options.weightsprefix + VIA_SUFFIX))
    except InvalidGenerator:
        if options.intermediate > 0:
            print("Error: no valid edges for generating intermediate points", file=sys.stderr)
            return None
        else:
            via_generator = None

    return RandomTripGenerator(
        source_generator, sink_generator, via_generator, options.intermediate, options.persons,
        options.returnToOrigin)


def is_walk_attribute(attr):
    for cand in ['arrivalPos', 'speed=', 'duration=', 'busStop=']:
        if cand in attr:
            return True
    return False


def is_persontrip_attribute(attr):
    for cand in ['vTypes', 'modes']:
        if cand in attr:
            return True
    return False


def is_person_attribute(attr):
    for cand in ['departPos', 'type']:
        if cand in attr:
            return True
    return False


def is_vehicle_attribute(attr):
    # speedFactor could be used in vType and vehicle but we need it in the vType
    # to allow for the multi-parameter version
    for cand in ['depart', 'arrival', 'line', 'personNumber', 'containerNumber', 'type']:
        if cand in attr:
            return True
    return False


def split_trip_attributes(options):
    tripattrs = options.tripattrs
    # handle attribute values with a space
    # assume that no attribute value includes an '=' sign
    allattrs = []
    for a in tripattrs.split():
        if "=" in a:
            allattrs.append(a)
        else:
            if len(allattrs) == 0:
                print("Warning: invalid trip-attribute '%s'" % a)
            else:
                allattrs[-1] += ' ' + a

    # figure out which of the tripattrs belong to the <person> or <vehicle>,
    # which belong to the <vType> and which belong to the <walk> or <persontrip>
    vehicleattrs = []
    personattrs = []
    vtypeattrs = []
    otherattrs = []
    for a in allattrs:
        if options.persons:
            if is_walk_attribute(a) or is_persontrip_attribute(a):
                otherattrs.append(a)
            elif is_person_attribute(a):
                personattrs.append(a)
            else:
                vtypeattrs.append(a)
        else:
            if is_vehicle_attribute(a):
                vehicleattrs.append(a)
            else:
                vtypeattrs.append(a)

    if not options.vehicle_class:
        if options.persons:
            personattrs += vtypeattrs
        else:
            vehicleattrs += vtypeattrs
        vtypeattrs = []

    return (prependSpace(' '.join(vtypeattrs)),
            prependSpace(' '.join(vehicleattrs)),
            prependSpace(' '.join(personattrs)),
            prependSpace(' '.join(otherattrs)))


def prependSpace(s):
    if len(s) == 0 or s[0] == " ":
        return s
    else:
        return " " + s


def samplePosition(edge):
    return random.uniform(0.0, edge.getLength())


def getElement(options):
    if options.persons:
        if options.flows > 0:
            return "personFlow"
        else:
            return "person"
    else:
        if options.flows > 0:
            return "flow"
        else:
            return "trip"


def transit_stop_id(element):
    return element.get("busStop") or element.get("trainStop")


def transit_route_choices(element, routes):
    if element is None:
        return [None]
    if element.tag == "routeDistribution":
        alternatives = element.findall("route") + [
            routes.get(route_id) for route_id in element.get("routes", "").split()]
        return [route for alternative in alternatives for route in transit_route_choices(alternative, routes)]
    return [routes.get(element.get("refId"), element)]


def transit_time_ms(value):
    seconds = parseTime(value)
    if seconds is None or not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Invalid scheduled departure time")
    return int(1000 * seconds + 0.5)


def first_transit_stop(service, route, stop_ids, depart):
    route_stops = [] if route is None else route.findall("stop")
    service_stops = service.findall("stop")
    offset = depart if service.tag == "flow" or service.get("route") else 0
    schedule = [(stop, offset) for stop in route_stops] + [(stop, 0) for stop in service_stops]
    if service.tag == "flow":
        # Flows contribute their route stops and then their own stops.
        ordered = schedule
    else:
        # Match the order used when DUARouter adds stops to a vehicle.
        ordered = []
        for stop, offset in schedule:
            index = stop.get("index", "end")
            if index in ("end", "fit"):
                ordered.append((stop, offset))
            else:
                ordered.insert(int(index), (stop, offset))
    for stop, offset in ordered:
        stop_id = transit_stop_id(stop)
        if stop_id:
            until = stop.get("until")
            if stop_id in stop_ids and until is not None:
                return stop_id, offset + transit_time_ms(until)
            break
    return None


def transit_headway(service, begin):
    if service.get("period") is not None:
        return transit_time_ms(service.get("period"))
    if service.get("vehsPerHour") is not None:
        return int(3600000 / float(service.get("vehsPerHour")) + 0.5)
    if service.get("number") is not None:
        end = transit_time_ms(service.get("end")) if service.get("end") is not None else begin + 86400000
        return (end - begin) // int(service.get("number"))
    return 0


def transit_first_stops(additional_files):
    pending = [path.strip() for path in additional_files.split(",") if path.strip()]
    elements = []
    seen = set()
    while pending:
        path = os.path.abspath(pending.pop())
        if path in seen:
            continue
        seen.add(path)
        with openz(path, "rb") as source:
            for element in ElementTree.parse(source).getroot():
                if element.tag == "include":
                    pending.append(os.path.join(os.path.dirname(path), element.get("href")))
                else:
                    elements.append(element)
    stop_ids = {element.get("id") for element in elements if element.tag in ("busStop", "trainStop")}
    routes = {element.get("id"): element for element in elements
              if element.tag in ("route", "routeDistribution")}
    vehicles = {}
    flows = {}
    for service in elements:
        if service.tag not in ("vehicle", "trip", "flow") or service.get("line") in (None, "", "taxi"):
            continue
        flow = service.tag == "flow"
        if flow and (service.get("probability") is not None or service.get("period", "").startswith("exp(")):
            continue
        try:
            depart = transit_time_ms(service.get("begin" if flow else "depart", "0"))
            inline = next((child for child in service if child.tag in ("route", "routeDistribution")), None)
            route = inline if inline is not None else routes.get(service.get("route"))
            first_stops = {first_transit_stop(service, alternative, stop_ids, depart)
                           for alternative in transit_route_choices(route, routes)}
            headway = transit_headway(service, depart) if flow else 0
            count = int(service.get("number", "2147483647")) if flow else 1
            end = transit_time_ms(service.get("end")) if flow and service.get("end") is not None else float("inf")
        except (ValueError, ZeroDivisionError):
            continue
        if len(first_stops) == 1 and None not in first_stops:
            (flows if flow else vehicles)[service.get("id")] = (*first_stops.pop(), depart, headway, count, end)
    return vehicles, flows


def board_fringe_riders(routefile, additional_files, fringe_origins):
    vehicles, flows = transit_first_stops(additional_files)
    if not vehicles and not flows:
        return
    with openz(routefile, "rb") as source:
        document = minidom.parse(source)
    root = document.documentElement
    elements = [child for child in root.childNodes if child.nodeType == child.ELEMENT_NODE]
    triggered = []
    for person in elements:
        person_id = person.getAttribute("id")
        if person.tagName != "person" or person_id not in fringe_origins:
            continue
        stages = [child for child in person.childNodes
                  if child.nodeType == child.ELEMENT_NODE and child.tagName != "param"]
        boarding = fringe_origins[person_id]
        initial = []
        if stages and stages[0].tagName == "stop" and boarding:
            initial.append(stages.pop(0))
        if stages and stages[0].tagName == "walk":
            walk = stages.pop(0)
            boarding = walk.getAttribute("busStop") or walk.getAttribute("trainStop")
            initial.append(walk)
        if not boarding or not stages or stages[0].tagName != "ride":
            continue
        ride = stages[0]
        intended = ride.getAttribute("intended") or ride.getAttribute("lines")
        first_stop = vehicles.get(intended)
        index = 0
        if first_stop is None:
            first_stop = flows.get(intended)
            if first_stop is not None:
                intended += ".0"
            else:
                flow_id, dot, instance = intended.rpartition(".")
                if dot and instance.isascii() and instance.isdecimal() and len(instance) <= 10:
                    index = int(instance)
                    if instance == str(index):
                        first_stop = flows.get(flow_id)
        if first_stop is None:
            continue
        stop, until, begin, headway, count, end = first_stop
        if boarding != stop or index >= count or begin + index * headway >= end:
            continue
        if index > 0 and headway <= 0:
            continue
        boarding_time = ride.getAttribute("depart")
        if not boarding_time:
            continue
        # A service may return to the same stop or share a schedule with another flow.
        precision = len(boarding_time.partition(".")[2])
        if abs(transit_time_ms(boarding_time) - (until + index * headway)) > 501 * 10**(-precision):
            continue
        for stage in initial:
            after = stage.nextSibling
            person.removeChild(stage)
            if after is not None and after.nodeType == after.TEXT_NODE and not after.data.strip():
                person.removeChild(after)
        person.setAttribute("depart", "triggered")
        ride.setAttribute("lines", intended)
        for attribute in ("from", "depart", "intended"):
            if ride.hasAttribute(attribute):
                ride.removeAttribute(attribute)
        triggered.append(person)
    if not triggered:
        return
    # Register riders before any time-sorted plans can defer their loading.
    definitions = [child for child in elements if child.tagName in (
        "vType", "vTypeDistribution", "route", "routeDistribution")]
    early = set(definitions + triggered)
    ordered = definitions + triggered + [child for child in elements if child not in early]
    for child in list(root.childNodes):
        root.removeChild(child)
    for child in ordered:
        root.appendChild(document.createTextNode("\n    "))
        root.appendChild(child)
    root.appendChild(document.createTextNode("\n"))
    path = os.path.abspath(routefile)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(path)) as staging:
        temporary = os.path.join(staging, os.path.basename(path))
        with openz(temporary, "w") as output:
            output.write('<?xml version="1.0" encoding="UTF-8"?>\n\n')
            for child in document.childNodes:
                child.writexml(output)
                output.write("\n\n" if child.nodeType == child.COMMENT_NODE else "\n")
        os.replace(temporary, path)


def main(options):
    if all([period == 0 for period in options.period]):
        print("Warning: All intervals are empty.", file=sys.stderr)
        return False

    if not options.random:
        random.seed(options.seed)

    if options.min_distance > options.net.getBBoxDiameter() * (options.intermediate + 1):
        options.intermediate = int(math.ceil(options.min_distance / options.net.getBBoxDiameter())) - 1
        print(("Warning: Using %s intermediate waypoints to achieve a minimum trip length of %s in a network "
               "with diameter %.2f.") % (options.intermediate, options.min_distance, options.net.getBBoxDiameter()),
              file=sys.stderr)

    if options.angle_weight != 1:
        xmin, ymin, xmax, ymax = options.net.getBoundary()
        options.angle_center = (xmin + xmax) / 2, (ymin + ymax) / 2

    trip_generator = buildTripGenerator(options.net, options)

    if trip_generator and options.weights_outprefix:
        idPrefix = ""
        if options.tripprefix:
            idPrefix = options.tripprefix + "."
        trip_generator.source_generator.write_weights(
            options.weights_outprefix + SOURCE_SUFFIX,
            idPrefix + "src", options.begin, options.end)
        trip_generator.sink_generator.write_weights(
            options.weights_outprefix + DEST_SUFFIX,
            idPrefix + "dst", options.begin, options.end)
        if trip_generator.via_generator:
            trip_generator.via_generator.write_weights(
                options.weights_outprefix + VIA_SUFFIX,
                idPrefix + "via", options.begin, options.end)

    createTrips(options, trip_generator)

    # return wether trips could be generated as requested
    return trip_generator is not None


def createTrips(options, trip_generator, rerunFactor=None, skipValidation=False):
    idx = 0

    vtypeattrs, tripattrs, personattrs, otherattrs = split_trip_attributes(options)

    vias = {}
    generatedTrips = []  # (label, origin, destination, intermediate)
    validatedTrips = []  # (origin, destination, intermediate)
    fringe_origins = {}
    record_fringe = (options.persons and not options.flows and not options.personrides
                     and options.routefile and not options.marouter and options.additional
                     and options.modes is not None
                     and rerunFactor is None)

    time_delta = (parseTime(options.end) - parseTime(options.begin)) / len(options.period)
    times = [parseTime(options.begin) + i * time_delta for i in range(len(options.period) + 1)]
    times = list(map(intIfPossible, times))

    def generate_origin_destination(trip_generator, options):
        source_edge, sink_edge, intermediate = trip_generator.get_trip(
            options.min_distance, options.max_distance, options.maxtries,
            options.junctionTaz, options.min_dist_fringe)
        return source_edge, sink_edge, intermediate

    def generate_attributes(idx, departureTime, arrivalTime, origin, destination, intermediate, options):
        label = "%s%s" % (options.tripprefix, idx)
        if options.persons:
            combined_attrs = ""
        else:
            combined_attrs = tripattrs
        arrivalPos = ""
        if options.randomDepartPos:
            randomPosition = samplePosition(origin)
            combined_attrs += ' departPos="%.2f"' % randomPosition
        if options.randomArrivalPos:
            randomPosition = samplePosition(destination)
            arrivalPos = ' arrivalPos="%.2f"' % randomPosition
            if not options.persons:
                combined_attrs += arrivalPos
        if options.fringeattrs and origin.is_fringe(
                origin._incoming, checkJunctions=options.fringeJunctions):
            combined_attrs += " " + options.fringeattrs
        if options.junctionTaz:
            attrFrom = ' fromJunction="%s"' % origin.getFromNode().getID()
            attrTo = ' toJunction="%s"' % destination.getToNode().getID()
        else:
            attrFrom = ' from="%s"' % origin.getID()
            attrTo = ' to="%s"' % destination.getID()
        from_stop = None
        if options.fromStops:
            stop_attribute, from_stop = random.choice(options.edgeFromStops[origin.getID()])
            attrFrom = ' %s="%s"' % (stop_attribute, from_stop)
        if options.toStops:
            attrTo = ' %s="%s"' % random.choice(options.edgeToStops[destination.getID()])
        via = ""
        if intermediate:
            via = ' via="%s" ' % ' '.join(
                [e.getID() for e in intermediate])
            if options.validate:
                vias[label] = via
        return label, combined_attrs, attrFrom, attrTo, via, arrivalPos, from_stop

    def generate_one_plan(combined_attrs, attrFrom, attrTo, arrivalPos, intermediate, options):
        element = "personTrip"
        attrs = otherattrs + arrivalPos
        if options.fromStops:
            fouttrips.write('        <stop%s duration="0"/>\n' % attrFrom)
            attrFrom = ''
        if options.personrides:
            element = "ride"
            attrs = ' lines="%s%s"' % (options.personrides, otherattrs)
        elif options.modes is None:
            element = "walk"
        if intermediate:
            fouttrips.write('        <%s%s to="%s"%s/>\n' % (element, attrFrom, intermediate[0].getID(), attrs))
            for edge in intermediate[1:]:
                fouttrips.write('        <%s to="%s"%s/>\n' % (element, edge.getID(), attrs))
            fouttrips.write('        <%s%s%s/>\n' % (element, attrTo, attrs))
        else:
            fouttrips.write('        <%s%s%s%s/>\n' % (element, attrFrom, attrTo, attrs))

    def generate_one_person(label, combined_attrs, attrFrom, attrTo, arrivalPos, departureTime, intermediate, options):
        fouttrips.write(
            '    <person id="%s" depart="%.2f"%s%s>\n' % (label, departureTime, personattrs, combined_attrs))
        generate_one_plan(combined_attrs, attrFrom, attrTo, arrivalPos, intermediate, options)
        fouttrips.write('    </person>\n')

    def generate_one_flow(label, combined_attrs, departureTime, arrivalTime, period, options, timeIdx):
        if len(options.period) > 1:
            label = label + "#%s" % timeIdx
        if options.binomial:
            for j in range(options.binomial):
                fouttrips.write(('    <flow id="%s#%s" begin="%s" end="%s" probability="%.2f"%s/>\n') % (
                    label, j, departureTime, arrivalTime, 1.0 / period / options.binomial,
                    combined_attrs))
        elif options.poisson:
            fouttrips.write(('    <flow id="%s" begin="%s" end="%s" period="exp(%s)"%s/>\n') % (
                label, departureTime, arrivalTime, 1 / (period * options.flows), combined_attrs))
        else:
            fouttrips.write(('    <flow id="%s" begin="%s" end="%s" period="%s"%s/>\n') % (
                label, departureTime, arrivalTime, intIfPossible(period * options.flows), combined_attrs))

    def generate_one_personflow(label, combined_attrs, attrFrom, attrTo, arrivalPos,
                                departureTime, arrivalTime, period, options, timeIdx):
        if len(options.period) > 1:
            label = label + "#%s" % timeIdx
        if options.binomial:
            for j in range(options.binomial):
                fouttrips.write(('    <personFlow id="%s#%s" begin="%s" end="%s" probability="%.2f"%s>\n') % (
                    label, j, departureTime, arrivalTime, 1.0 / period / options.binomial,
                    combined_attrs))
                generate_one_plan(combined_attrs, attrFrom, attrTo, arrivalPos, intermediate, options)
                fouttrips.write('    </personFlow>\n')
        else:
            if options.poisson:
                fouttrips.write(('    <personFlow id="%s" begin="%s" end="%s" period="exp(%s)"%s>\n') % (
                    label, departureTime, arrivalTime, 1 / (period * options.flows), combined_attrs))
            else:
                fouttrips.write(('    <personFlow id="%s" begin="%s" end="%s" period="%s"%s>\n') % (
                    label, departureTime, arrivalTime, intIfPossible(period * options.flows), combined_attrs))
            generate_one_plan(combined_attrs, attrFrom, attrTo, arrivalPos, intermediate, options)
            fouttrips.write('    </personFlow>\n')

    def generate_one_trip(label, combined_attrs, departureTime):
        fouttrips.write('    <trip id="%s" depart="%.2f"%s/>\n' % (
            label, departureTime, combined_attrs))

    def generate_one(idx, departureTime, arrivalTime, period, origin, destination, intermediate, timeIdx=None):
        try:
            label, combined_attrs, attrFrom, attrTo, via, arrivalPos, from_stop = generate_attributes(
                idx, departureTime, arrivalTime, origin, destination, intermediate, options)
            generatedTrips.append((label, origin, destination, intermediate))
            if record_fringe and is_weighted_fringe(origin, origin.getIncoming(), options):
                fringe_origins[label] = from_stop

            if options.persons:
                if options.flows > 0:
                    generate_one_personflow(label, combined_attrs, attrFrom, attrTo, arrivalPos,
                                            departureTime, arrivalTime, period, options, timeIdx)
                else:
                    generate_one_person(label, combined_attrs, attrFrom, attrTo, arrivalPos,
                                        departureTime, intermediate, options)
            else:
                if options.jtrrouter:
                    attrTo = ''

                combined_attrs = attrFrom + attrTo + via + combined_attrs

                if options.flows > 0:
                    generate_one_flow(label, combined_attrs, departureTime, arrivalTime, period, options, timeIdx)
                else:
                    generate_one_trip(label, combined_attrs, departureTime)

        except Exception as exc:
            print(exc, file=sys.stderr)

        return idx + 1

    with openz(options.tripfile, 'w') as fouttrips:
        sumolib.writeXMLHeader(fouttrips, "$Id$", "routes", options=options)
        if options.vehicle_class:
            vTypeDef = '    <vType id="%s" vClass="%s"%s/>\n' % (
                options.vtypeID, options.vehicle_class, vtypeattrs)
            if options.vtypeout:
                # ensure that trip output does not contain types, file may be
                # overwritten by later call to duarouter
                if options.additional is None:
                    options.additional = options.vtypeout
                elif options.vtypeout not in options.additional:
                    options.additional = options.additional + "," + options.vtypeout
                with openz(options.vtypeout, 'w') as fouttype:
                    sumolib.writeXMLHeader(fouttype, "$Id$", "additional", options=options)
                    fouttype.write(vTypeDef)
                    fouttype.write("</additional>\n")
            else:
                fouttrips.write(vTypeDef)
            tripattrs += ' type="%s"' % options.vtypeID
            personattrs += ' type="%s"' % options.vtypeID

        if trip_generator:
            if options.flows == 0:
                for i in range(len(times)-1):
                    time = departureTime = parseTime(times[i])
                    arrivalTime = parseTime(times[i+1])
                    period = options.period[i]
                    if rerunFactor is not None:
                        period /= rerunFactor
                    if period == 0.0:
                        continue
                    if options.binomial is None:
                        departures = []
                        if options.randomDepart:
                            subsecond = math.fmod(period, 1)
                            while time < arrivalTime:
                                rTime = random.randrange(int(departureTime), int(arrivalTime))
                                time += period
                                if subsecond != 0:
                                    # allow all multiples of subsecond to appear
                                    rSubSecond = math.fmod(
                                        subsecond * random.randrange(int(departureTime), int(arrivalTime)), 1)
                                    rTime = min(arrivalTime, rTime + rSubSecond)
                                departures.append(rTime)
                            departures.sort()
                        else:
                            # generate with constant spacing
                            while departureTime < arrivalTime:
                                departures.append(departureTime)
                                departureTime += period

                        for time in departures:
                            try:
                                origin, destination, intermediate = generate_origin_destination(trip_generator, options)
                                idx = generate_one(idx, time, arrivalTime, period, origin, destination, intermediate)
                            except Exception as exc:
                                print(exc, file=sys.stderr)
                    else:
                        time = departureTime
                        while time < arrivalTime:
                            # draw n times from a Bernoulli distribution
                            # for an average arrival rate of 1 / period
                            prob = 1.0 / period / options.binomial
                            for _ in range(options.binomial):
                                if random.random() < prob:
                                    try:
                                        origin, destination, intermediate = generate_origin_destination(
                                            trip_generator, options)
                                        idx = generate_one(idx, time, arrivalTime, period,
                                                           origin, destination, intermediate)
                                    except Exception as exc:
                                        print(exc, file=sys.stderr)
                            time += 1.0
            else:
                # generate flows
                try:
                    origins_destinations = [generate_origin_destination(
                        trip_generator, options) for _ in range(options.flows)]
                    for i in range(len(times)-1):
                        for j in range(options.flows):
                            departureTime = times[i]
                            arrivalTime = times[i+1]
                            period = options.period[i]
                            if rerunFactor is not None:
                                period /= rerunFactor
                            if period == 0.0:
                                continue
                            origin, destination, intermediate = origins_destinations[j]
                            generate_one(j, departureTime, arrivalTime, period, origin, destination, intermediate, i)
                            idx += 1
                except Exception as exc:
                    print(exc, file=sys.stderr)

        fouttrips.write("</routes>\n")

    # call duarouter for routes or validated trips
    args = ['-n', options.netfile, '-r', options.tripfile, '--ignore-errors', '--no-step-log']
    if options.additional is not None:
        args += ['--additional-files', options.additional]
    if options.remove_loops:
        args += ['--remove-loops']
    if options.vtypeout is not None:
        args += ['--vtype-output', options.vtypeout]
    if options.junctionTaz:
        args += ['--junction-taz']
    if options.threads is not None and options.threads > 1:
        args += ['--routing-threads', str(options.threads)]
    if options.verbose:
        args += ['-v', '--aggregate-warnings', '5']
    # Keep the first validation pass's diagnostics when retrying with rejected pairs removed.
    if options.errorlog and rerunFactor is None and not skipValidation:
        args += ['--error-log', options.errorlog]

    duargs = [DUAROUTER, '--alternatives-output', 'NUL'] + args
    maargs = [MAROUTER] + args

    if options.carWalkMode is not None:
        duargs += ['--persontrip.transfer.car-walk', options.carWalkMode]
    if options.walkfactor is not None:
        duargs += ['--persontrip.walkfactor', str(options.walkfactor)]
    if options.walkoppositefactor is not None:
        duargs += ['--persontrip.walk-opposite-factor', str(options.walkoppositefactor)]
    if options.randomRoutingFactor != 1:
        duargs += ['--weights.random-factor', str(options.randomRoutingFactor)]
    if options.flows > 0:
        duargs += ['--keep-flows']

    options_to_forward = sumolib.options.get_prefixed_options(options)
    for router, routerargs in [('duarouter', duargs), ('marouter', maargs)]:
        if router in options_to_forward:
            for option in options_to_forward[router]:
                if not option[0].startswith('--'):
                    option[0] = '--' + option[0]
                if option[0] not in routerargs:
                    routerargs += option
                else:
                    raise ValueError("The argument '%s' has already been passed without the %s prefix." % (
                                     option[0], router))

    redirect = None if options.verbose else subprocess.DEVNULL
    warningLimit = '5' if options.errorlog else '0'
    useRoutefileForValidation = bool(options.routefile and not options.marouter
                                     and options.validate and not skipValidation and rerunFactor is None)

    if options.routefile and rerunFactor is None:
        args2 = (maargs if options.marouter else duargs)[:]
        args2 += ['-o', options.routefile]
        if useRoutefileForValidation:
            if '--aggregate-warnings' not in args2:
                args2 += ['--aggregate-warnings', warningLimit]
        else:
            args2 += ['--no-warnings']
        if options.verbose:
            print("calling", " ".join(args2))
            sys.stdout.flush()
        subprocess.call(args2, stdout=redirect)
        sys.stdout.flush()
        sumolib.xml.insertOptionsHeader(options.routefile, options)

    if options.validate and not skipValidation:
        tmpTrips = options.tripfile + ".tmp"
        if useRoutefileForValidation:
            routeElem = "vehicle" if getElement(options) == "trip" else getElement(options)
            validLabels = set([t.id for t in sumolib.xml.parse_fast(options.routefile, routeElem, ['id'])])
        else:
            # write to temporary file because the input is read incrementally
            args2 = duargs + ['-o', tmpTrips, '--write-trips']
            if options.junctionTaz:
                args2 += ['--write-trips.junctions']
            if options.verbose:
                print("calling", " ".join(args2))
                sys.stdout.flush()
            elif rerunFactor is not None:
                args2 += ['--no-warnings']
            elif '--aggregate-warnings' not in args2:
                args2 += ['--aggregate-warnings', warningLimit]
            subprocess.call(args2, stdout=redirect)
            sys.stdout.flush()
            validLabels = set([t.id for t in sumolib.xml.parse_fast(tmpTrips, getElement(options), ['id'])])

        validatedTrips = [(o, d, i) for (label, o, d, i) in generatedTrips if label in validLabels]
        replaceWithTmp = False

        if rerunFactor is None:
            nRequested = idx
            nValid = len(validLabels)
            if nRequested > 0 and nValid < nRequested:
                successRate = nValid / nRequested
                if successRate < options.minSuccessRate:
                    print("Warning: Only %s out of %s requested %ss passed validation. "
                          "Set option --error-log for more details on the failure. "
                          "Set option --min-success-rate to find more valid trips." %
                          (nValid, nRequested, getElement(options)), file=sys.stderr)
                    replaceWithTmp = True
                else:
                    if not useRoutefileForValidation:
                        os.remove(tmpTrips)
                    if options.verbose:
                        print("Only %s out of %s requested %ss passed validation. Sampling again to find more." % (
                            nValid, nRequested, getElement(options)))

                    # 1. call the current trip_generator again to generate more valid origin-destination pairs
                    validatedTrips2 = createTrips(options, trip_generator, 1.2 / successRate - 1)
                    # 2. reconfigure trip_generator to only output valid pairs
                    trip_generator2 = CachedTripGenerator(validatedTrips + validatedTrips2)
                    # 3. call trip_generator again to output the desired number of trips
                    return createTrips(options, trip_generator2, skipValidation=True)

        if replaceWithTmp:
            if useRoutefileForValidation:
                args2 = [a for i, a in enumerate(duargs)
                         if a != '--error-log' and (i == 0 or duargs[i - 1] != '--error-log')]
                args2 += ['-o', tmpTrips, '--write-trips', '--no-warnings']
                if options.junctionTaz:
                    args2 += ['--write-trips.junctions']
                if options.verbose:
                    print("calling", " ".join(args2))
                    sys.stdout.flush()
                subprocess.call(args2, stdout=redirect)
                sys.stdout.flush()
            os.remove(options.tripfile)
            os.rename(tmpTrips, options.tripfile)
        elif not useRoutefileForValidation:
            os.remove(tmpTrips)

    if fringe_origins:
        board_fringe_riders(options.routefile, options.additional, fringe_origins)
    return validatedTrips


if __name__ == "__main__":
    try:
        if not main(get_options()):
            print("Error: Trips couldn't be generated as requested.", file=sys.stderr)
            sys.exit(1)
    except ValueError as e:
        print("Error:", e, file=sys.stderr)
        sys.exit(1)
