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

# @file    countConnectionsInDistricts.py
# @author  Daniel Krajzewicz
# @author  Michael Behrisch
# @author  Mirko Barthauer
# @date    2007-07-26

import os
import sys
from collections import Counter, defaultdict
from xml.sax import handler, make_parser

SUMO_HOME = os.environ.get('SUMO_HOME',
                           os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.append(os.path.join(SUMO_HOME, 'tools'))
from sumolib.options import ArgumentParser

# written into the net. All members are "private".


class NetDistrictConnectionCountingHandler(handler.ContentHandler):

    def __init__(self):
        self._currentID = ""
        self._districtCounts = defaultdict(Counter)

    def startElement(self, name, attrs):
        if name == 'taz':
            self._currentID = attrs['id']
        elif name in ('tazSource', 'tazSink'):
            self._districtCounts[self._currentID][name] += 1

    def writeResults(self, output):
        with open(output, "w") as output_file:
            for district, counts in self._districtCounts.items():
                print(district, counts["tazSource"], counts["tazSink"], sep=";", file=output_file)


ap = ArgumentParser()
ap.add_argument("-v", "--verbose", action="store_true", dest="verbose",
                default=False, help="tell me what you are doing")
ap.add_argument("-n", "--net-file", dest="netfile", category="input", type=ap.net_file, required=True,
                help="read TAZ definitions from FILE", metavar="FILE")
ap.add_argument("-o", "--output", dest="output", category="output", type=ap.file, required=True,
                help="write semicolon-separated source and sink counts to FILE", metavar="FILE")
options = ap.parse_args()

parser = make_parser()
reader = NetDistrictConnectionCountingHandler()
parser.setContentHandler(reader)
if options.verbose:
    print("Reading net '" + options.netfile + "'")
parser.parse(options.netfile)
reader.writeResults(options.output)
