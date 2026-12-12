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

# @file    poi_at_stops.py
# @author  Jakob Erdmann
# @date    2018-08-31

"""
Generates a PoI-file containing a PoI for each bus stop in the given net.
"""
from __future__ import absolute_import
from __future__ import print_function

import math
import os
import sys
from xml.etree.ElementTree import ParseError
from xml.sax import SAXException

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sumolib.net  # noqa
from sumolib.miscutils import openz  # noqa
from sumolib.xml import parse, quoteattr  # noqa


def main(args):
    if len(args) != 2:
        print("Usage: " + os.path.basename(__file__) + " <NET> <STOPS>", file=sys.stderr)
        return 1
    netfile, stops = args

    print("Reading net...")
    try:
        net = sumolib.net.readNet(netfile)
    except (IOError, SAXException, SyntaxError, ValueError, KeyError) as error:
        reason = "File does not exist." if "://" not in netfile and not os.path.exists(netfile) else str(error)
        print("Could not read network '%s': %s" % (netfile, reason), file=sys.stderr)
        return 1

    pois = []
    try:
        for stop in parse(stops, 'busStop'):
            lane = net.getLane(stop.lane)
            pos = (float(stop.startPos) + float(stop.endPos)) / 2
            xypos = sumolib.geomhelper.positionAtShapeOffset(lane.getShape(), pos)
            lon, lat = net.convertXY2LonLat(xypos[0], xypos[1])
            if any(math.isinf(coord) or math.isnan(coord) for coord in (lon, lat)):
                raise ValueError("Invalid geographic coordinates for bus stop '%s'." % stop.id)
            pois.append(u'    <poi id=%s type=%s color="1,0,0" layer="100" lon="%s" lat="%s"/>\n' % (
                quoteattr(stop.id, ensureUnicode=True), quoteattr(stop.name), lon, lat))
    except (IOError, ParseError, AttributeError, IndexError, KeyError, TypeError, ValueError, RuntimeError) as error:
        print("Could not generate POIs from '%s': %s" % (stops, error), file=sys.stderr)
        return 1

    print("Writing output...")
    try:
        with openz('pois.add.xml', 'w') as output:
            output.write(u'<?xml version="1.0" encoding="UTF-8"?>\n<additional>\n')
            output.writelines(pois)
            output.write(u'</additional>\n')
    except IOError as error:
        print("Could not write 'pois.add.xml': %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
