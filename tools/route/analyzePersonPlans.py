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

# @file    analyzePersonPlans.py
# @author  Jakob Erdmann
# @date    2019-09-13

"""
Count the number of different person plans in a route file
"""
from __future__ import absolute_import
from __future__ import print_function

import os
import sys
from collections import defaultdict
from xml.etree.ElementTree import ParseError

if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa


def get_options(args=None):
    parser = sumolib.options.ArgumentParser(description="Analyze person plans")
    parser.add_argument("-r", "--route-files", category='input', dest="routeFiles",
                        type=parser.route_file_list, required=True, help="Input route files")
    parser.add_argument("-w", "--merge-walks", dest="mergeWalks", action="store_true", help="merge subsequent walks")
    parser.add_argument("-p", "--public-prefixes", dest="public", help="Distinguish public transport modes by prefix")
    parser.add_argument("-i", "--ids", dest="ids", default=0, type=int,
                        help="List the given number of person ids for each type of plan")
    options = parser.parse_args(args=args)
    if not all(options.routeFiles.split(',')):
        parser.error("--route-files requires a comma-separated list of nonempty filenames")
    if options.public:
        options.public = options.public.split(',')
    else:
        options.public = []
    return options


def stageName(options, person, stage):
    if stage.name == 'ride':
        #  see MSStageTrip::getVehicles for customary prefix of automatically spawned vehicles
        if stage.lines is None:
            return 'public'
        elif stage.lines.startswith(person.id + "_"):
            return 'car'
        elif stage.lines == 'taxi':
            return 'taxi'
        else:
            if stage.intended is not None:
                for pType in options.public:
                    if pType in stage.intended:
                        return pType
            return 'public'
    else:
        return stage.name


def main(options):
    counts = defaultdict(list)
    for routeFile in options.routeFiles.split(','):
        try:
            for person in sumolib.xml.parse(routeFile, 'person'):
                stages = tuple([stageName(options, person, s) for s in person.getChildList()])
                if options.mergeWalks:
                    filtered = []
                    for s in stages:
                        if len(filtered) == 0 or s != filtered[-1]:
                            filtered.append(s)
                    stages = tuple(filtered)
                counts[stages].append(person.id)
        except (OSError, IOError, EOFError, ParseError) as error:
            reason = getattr(error, "strerror", None) or str(error)
            print("Could not read route file '{}' ({})".format(routeFile, reason), file=sys.stderr)
            return 1

    numPersons = sum(map(len, counts.values()))
    print("Loaded {} persons".format(numPersons))
    if not counts:
        return
    maxPadding = max(map(len, [' '.join(k) for k, v in counts.items()]))
    countSize = len(str(max([len(p) for k, p in counts.items()])))
    formatStr = "%" + str(countSize) + "s: %s%s"
    reverseCounts = [(len(p), k) for k, p in counts.items()]
    for count, k in sorted(reverseCounts):
        stages = ' '.join(k)
        examples = ""
        if options.ids > 0:
            padding = " " * (maxPadding - len(stages))
            examples = padding + " - " + ','.join(counts[k][:options.ids])
        print(formatStr % (count, stages, examples))


if __name__ == "__main__":
    sys.exit(main(get_options()))
