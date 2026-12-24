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

# @file    routecheck.py
# @author  Michael Behrisch
# @author  Jakob Erdmann
# @author  Yun-Pang Floetteroed
# @date    2007-03-09

"""
This script does simple checks for the routes on a given network.
Warnings will be issued if there is an unknown edge in the route,
if the route is disconnected,
or if a route uses legacy text edges. SUMO resolves routes defined only by stops.
If one specifies -f or --fix all route files will be fixed
(if possible). At the moment this means adding an intermediate edge
if just one link is missing in a disconnected route, or adding an edges
attribute if it is missing.
All changes are documented within the output file which has the same name
as the input file with an additional .fixed suffix.
If the route file uses the old format (<route>edge1 edge2</route>)
this is changed without adding comments. The same is true for camelCase
changes of attributes.
"""
from __future__ import print_function
from __future__ import absolute_import
from collections import defaultdict
from xml.sax import saxutils, make_parser, handler
import os
import sys
if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
else:
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import sumolib  # noqa
from sumolib.options import ArgumentParser  # noqa
try:
    from StringIO import StringIO
except ImportError:
    from io import StringIO

camelCase = {"departlane": "departLane",
             "departpos": "departPos",
             "departspeed": "departSpeed",
             "arrivallane": "arrivalLane",
             "arrivalpos": "arrivalPos",
             "arrivalspeed": "arrivalSpeed",
             "maxspeed": "maxSpeed",
             "bus_stop": "busStop",
             "vclass": "vClass",
             "fromtaz": "fromTaz",
             "totaz": "toTaz",
             "no": "number",
             "vtype": "vType",
             "vtypeDistribution": "vTypeDistribution",
             "tripdef": "trip"}

deletedKeys = defaultdict(list)
deletedKeys["route"] = ["edges", "multi_ref"]

STOP_LOCATION_ATTRS = ("edge", "lane", "busStop", "bus_stop", "trainStop", "containerStop",
                       "chargingStation", "parkingArea", "overheadWireSegment")


class NetReader(handler.ContentHandler):

    def __init__(self):
        self._nb = {}

    def startElement(self, name, attrs):
        if name == 'edge' and ('function' not in attrs or attrs['function'] != 'internal'):
            self._nb[attrs['id']] = set()
        elif name == 'connection':
            if attrs['from'] in self._nb and attrs['to'] in self._nb:
                self._nb[attrs['from']].add(attrs['to'])

    def hasEdge(self, edge):
        return edge in self._nb

    def isNeighbor(self, orig, dest):
        return dest in self._nb[orig]

    def getIntermediateEdge(self, orig, dest):
        for inter in self._nb[orig]:
            if dest in self._nb[inter]:
                return inter
        return ''


class RouteReader(handler.ContentHandler):

    def __init__(self, net, outFileName):
        self._vID = ''
        self._inVehicle = False
        self._routeID = ''
        self._routeString = ''
        self._addedString = ''
        self._net = net
        if outFileName:
            self._out = open(outFileName, 'w', encoding='utf-8')
        else:
            self._out = None
        self._fileOut = None
        self._preRouteOut = None
        self._routeAttrs = None
        self._hasEdgesAttr = False
        self._routeStopsHaveLocation = []
        self._hasNestedInRoute = False
        self._pendingStartTag = False
        self._invalidRoutes = set()
        self._hasInvalidRef = False
        self._isRouteValid = True
        self._changed = False

    def startDocument(self):
        if self._out:
            sumolib.xml.writeHeader(self._out, root=None, options=options)

    def endDocument(self):
        if self._out:
            self._out.close()
            if not self._changed:
                os.remove(self._out.name)

    def condOutputRedirect(self):
        if self._out and not self._fileOut:
            self._fileOut = self._out
            self._out = StringIO()

    def endOutputRedirect(self):
        if self._fileOut:
            if not self._isRouteValid:
                self._changed = True
                self._fileOut.write("<!-- ")
            self._fileOut.write(self._out.getvalue())
            if not self._isRouteValid:
                self._fileOut.write(" -->")
            if self._addedString != '':
                self._fileOut.write(
                    "<!-- added edges: " + self._addedString + "-->")
                self._addedString = ''
            self._out.close()
            self._out = self._fileOut
            self._fileOut = None
            self._isRouteValid = True

    def finishStartTag(self):
        if self._pendingStartTag:
            self._out.write('>')
            self._pendingStartTag = False

    def startElement(self, name, attrs):
        self.finishStartTag()
        if name in ('vehicle', 'flow'):
            self._inVehicle = True
            if 'route' not in attrs:
                self.condOutputRedirect()
                self._vID = attrs['id']
            elif attrs['route'] in self._invalidRoutes:
                self.condOutputRedirect()
                self._vID = attrs['id']
                self._hasInvalidRef = True
        elif name == 'person':
            self.condOutputRedirect()
            self._vID = attrs['id']
        if name == 'walk' and attrs.get('route') in self._invalidRoutes:
            self._hasInvalidRef = True
        if name == 'route':
            self.condOutputRedirect()
            if 'id' in attrs:
                self._routeID = attrs['id']
            else:
                self._routeID = "for vehicle " + self._vID
            self._routeString = ''
            self._hasEdgesAttr = 'edges' in attrs
            if self._hasEdgesAttr:
                self._routeString = attrs['edges']
            self._routeStopsHaveLocation = []
            self._routeAttrs = dict(attrs)
            self._hasNestedInRoute = False
            if self._out:
                self._preRouteOut = self._out
                self._out = StringIO()
            return
        elif self._routeID:
            self._hasNestedInRoute = True
            if name == 'stop' and not self._hasEdgesAttr and not self._inVehicle:
                self._routeStopsHaveLocation.append(
                    any(attrs.get(key) for key in STOP_LOCATION_ATTRS)
                    or all(attrs.get(key) for key in ('x', 'y'))
                    or all(attrs.get(key) for key in ('lon', 'lat')))
            if name not in ("stop", "param"):
                print(
                    "Warning: This script does not handle nested '%s' elements properly." % name)
        if self._out:
            if name in camelCase:
                name = camelCase[name]
                self._changed = True
            self._out.write('<' + name)
            if options.fix_length and 'length' in attrs and 'minGap' not in attrs:
                length = float(attrs["length"])
                minGap = 2.5
                if 'guiOffset' in attrs:
                    minGap = float(attrs["guiOffset"])
                attrs = dict(attrs)
                attrs["length"] = str(length - minGap)
                attrs["minGap"] = str(minGap)
                self._changed = True
            for key, value in sorted(attrs.items()):
                if key in camelCase:
                    key = camelCase[key]
                    self._changed = True
                if key not in deletedKeys[name]:
                    self._out.write(' %s=%s' % (key, saxutils.quoteattr(value)))
            self._pendingStartTag = name in ("ride", "stop", "walk", "param")
            if not self._pendingStartTag:
                self._out.write('>')

    def endElement(self, name):
        if name in ('vehicle', 'flow'):
            self._inVehicle = False
        if self._pendingStartTag:
            self._out.write('/>')
            self._pendingStartTag = False
            return
        if name == 'route':
            # SUMO resolves the stop locations and the path between them.
            inferFromStops = (bool(self._routeStopsHaveLocation) and all(self._routeStopsHaveLocation)
                              and not self._routeString.strip())
            if not self._hasEdgesAttr and not inferFromStops:
                self._changed = True
                print("Warning: No edges attribute in route " + self._routeID)
            self._isRouteValid = inferFromStops or self.testRoute()
            if not self._isRouteValid and self._routeAttrs and 'id' in self._routeAttrs:
                self._invalidRoutes.add(self._routeAttrs['id'])
            childrenStr = ''
            if self._preRouteOut is not None:
                childrenStr = self._out.getvalue()
                self._out.close()
                self._out = self._preRouteOut
                self._preRouteOut = None
            if self._out:
                self._out.write('<route')
                for key, value in sorted(self._routeAttrs.items()):
                    if key in camelCase:
                        key = camelCase[key]
                        self._changed = True
                    if key not in deletedKeys['route']:
                        self._out.write(' %s=%s' % (key, saxutils.quoteattr(value)))
                if not inferFromStops:
                    edgeAttr = saxutils.quoteattr(' '.join(self._routeString.split()))
                    self._out.write(' edges=%s' % edgeAttr)
                if self._hasNestedInRoute:
                    self._out.write('>%s</route>' % childrenStr)
                else:
                    self._out.write('/>')
            self._routeID = ''
            self._routeString = ''
            self._routeAttrs = None
            self._hasNestedInRoute = False
            if self._vID == '':
                self.endOutputRedirect()
        elif name in ('vehicle', 'flow', 'person') and self._vID != '':
            if self._hasInvalidRef:
                self._isRouteValid = False
                self._hasInvalidRef = False
            self._vID = ''
            if self._out:
                self._out.write('</%s>' % camelCase.get(name, name))
            self.endOutputRedirect()
        elif self._out:
            self._out.write('</%s>' % camelCase.get(name, name))

    def characters(self, content):
        self.finishStartTag()
        if self._routeID != '' and not self._hasEdgesAttr:
            self._routeString += content
        elif self._out:
            self._out.write(saxutils.escape(content))

    def testRoute(self):
        if self._routeID != '':
            returnValue = True
            edgeList = self._routeString.split()
            if len(edgeList) == 0:
                print("Warning: Route %s is empty" % self._routeID)
                return False
            if net is None:
                return True
            doConnectivityTest = True
            cleanedEdgeList = []
            for v in edgeList:
                if self._net.hasEdge(v):
                    cleanedEdgeList.append(v)
                else:
                    print(
                        "Warning: Unknown edge " + v + " in route " + self._routeID)
                    returnValue = False
            while doConnectivityTest:
                doConnectivityTest = False
                for i, v in enumerate(cleanedEdgeList):
                    if i < len(cleanedEdgeList) - 1 and not self._net.isNeighbor(v, cleanedEdgeList[i + 1]):
                        print("Warning: Route " + self._routeID +
                              " disconnected between " + v + " and " + cleanedEdgeList[i + 1])
                        interEdge = self._net.getIntermediateEdge(
                            v, cleanedEdgeList[i + 1])
                        if interEdge != '':
                            cleanedEdgeList.insert(i + 1, interEdge)
                            self._changed = True
                            self._addedString += interEdge + " "
                            self._routeString = ' '.join(cleanedEdgeList)
                            doConnectivityTest = True
                            break
                        returnValue = False
            return returnValue
        return False

    def ignorableWhitespace(self, content):
        if self._out:
            self._out.write(content)

    def processingInstruction(self, target, data):
        if self._out:
            self.finishStartTag()
            self._out.write('<?%s %s?>' % (target, data))


ap = ArgumentParser()
ap.add_argument("-v", "--verbose", action="store_true",
                default=False, help="tell me what you are doing")
ap.add_argument("-f", "--fix", action="store_true",
                default=False, help="fix errors into '.fixed' file")
ap.add_argument("-l", "--fix-length", action="store_true",
                default=False, help="fix vehicle type's length and guiOffset attributes")
ap.add_argument("-i", "--inplace", action="store_true",
                default=False, help="replace original files")
ap.add_argument("-n", "--net", category="input", type=ap.net_file, help="network to check connectivity")
ap.add_argument("routes", category="input", type=ap.file, nargs="+", help="route files to check")
options = ap.parse_args()
parser = make_parser()
net = None
if options.net:
    net = NetReader()
    parser.setContentHandler(net)
    parser.parse(options.net)
parser.setContentHandler(RouteReader(net, ''))

if options.fix_length:
    deletedKeys["vType"] += ['guiOffset']

for f in options.routes:
    ffix = f + '.fixed'
    if options.fix:
        if options.verbose:
            print("fixing " + f)
        parser.setContentHandler(RouteReader(net, ffix))
    else:
        if options.verbose:
            print("checking " + f)
    parser.parse(f)
    if options.fix and os.path.exists(ffix) and options.inplace:
        os.replace(ffix, f)
