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

# @file    sort_routes.py
# @author  Jakob Erdmann
# @author  Michael Behrisch
# @author  Pieter Loof
# @date    2011-07-14

from __future__ import absolute_import
from __future__ import print_function
import os
import sys
from codecs import BOM_UTF8, BOM_UTF16_BE, BOM_UTF16_LE, lookup
from xml.dom import pulldom
from xml.parsers import expat
from xml.sax import handler
from xml.sax import make_parser

sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
from sumolib.options import ArgumentParser  # noqa
from sumolib.miscutils import parseTime  # noqa
import sumolib  # noqa

DEPART_ATTRS = {'vehicle': 'depart', 'trip': 'depart', 'flow': 'begin', 'person': 'depart'}


def _get_xml_encoding(filename):
    """Read only the XML prologue to select the file's encoding."""
    encoding = "utf-8"

    class HeaderRead(Exception):
        pass

    def read_declaration(_version, declared, _standalone):
        nonlocal encoding
        if declared:
            encoding = declared
        raise HeaderRead

    def read_root(_name, _attrs):
        raise HeaderRead

    parser = expat.ParserCreate()
    parser.XmlDeclHandler = read_declaration
    parser.StartElementHandler = read_root
    with open(filename, "rb") as stream:
        prefix = stream.read(3)
        for bom, codec in ((BOM_UTF8, "utf-8-sig"), (BOM_UTF16_BE, "utf-16-be"), (BOM_UTF16_LE, "utf-16-le")):
            if prefix.startswith(bom):
                return codec
        stream.seek(0)
        try:
            for chunk in iter(lambda: stream.read(4096), b""):
                parser.Parse(chunk, False)
        except HeaderRead:
            pass
    return encoding


def get_options(args=None):
    ap = ArgumentParser()
    ap.add_argument("-o", "--outfile", category="output", type=ap.file, help="name of output file")
    ap.add_argument("-b", "--big", action="store_true", default=False,
                    help="Use alternative sorting strategy for large files (slower but more memory efficient)")
    ap.add_argument("-v", "--verbose", action="store_true", default=False,
                    help="Tell me what you are doing")
    ap.add_argument("routefile", category="input", type=ap.file, help="route file whose routes should be sorted")
    options = ap.parse_args(args=args)
    if options.outfile is None:
        options.outfile = options.routefile + ".sorted"
    return options


def sort_departs(routefile, outfile, verbose):
    if isinstance(routefile, str):
        stream = open(routefile, 'rb')
    else:
        stream = routefile
        stream.seek(0)
    routes_doc = pulldom.parse(stream)
    vehicles = []
    root = None
    for event, parsenode in routes_doc:
        if event == pulldom.START_ELEMENT:
            if root is None:
                root = parsenode.localName
                sumolib.writeXMLHeader(outfile, root=root, includeXMLDeclaration=False)
                continue
            routes_doc.expandNode(parsenode)
            departAttr = DEPART_ATTRS.get(parsenode.localName)
            if departAttr is not None:
                startString = parsenode.getAttribute(departAttr)
                if startString == "triggered":
                    start = -1  # before everything else
                else:
                    start = parseTime(startString)
                vehicles.append(
                    (start, parsenode.toprettyxml(indent="", newl="")))
            else:
                # copy to output
                outfile.write(
                    " " * 4 + parsenode.toprettyxml(indent="", newl="") + "\n")

    if verbose:
        print('read %s elements.' % len(vehicles))
    vehicles.sort(key=lambda v: v[0])
    for _, vehiclexml in vehicles:
        outfile.write(" " * 4 + vehiclexml + "\n")
    outfile.write("</%s>\n" % root)
    if verbose:
        print('wrote %s elements.' % len(vehicles))
    if isinstance(routefile, str):
        stream.close()


class RouteHandler(handler.ContentHandler):

    def __init__(self, elements_with_depart):
        self.elements_with_depart = elements_with_depart
        self._depart = None

    def setDocumentLocator(self, locator):
        self.locator = locator

    def startElement(self, name, attrs):
        if name in DEPART_ATTRS.keys():
            startString = attrs[DEPART_ATTRS[name]]
            if startString == "triggered":
                self._depart = -1
            else:
                self._depart = parseTime(startString)
            self._start_line = self.locator.getLineNumber()
        if name == "ride" and self._depart == -1 and "depart" in attrs:
            # this is at least the attempt to put triggered persons behind their vehicle
            # it probably works only for vehroute output
            self._depart = parseTime(attrs["depart"])

    def endElement(self, name):
        if name in DEPART_ATTRS.keys():
            end_line = self.locator.getLineNumber()
            self.elements_with_depart.append(
                (self._depart, self._start_line, end_line))
            self._depart = None


def create_line_index(file, verbose, encoding):
    if verbose:
        print("Building line offset index for %s" % file)
    result = []
    if lookup(encoding).name in ("utf-8", "utf-8-sig"):
        # UTF-8 line ends can be indexed without decoding each line.
        offset = 0
        with open(file, "rb") as f:
            for line in f:
                result.append(offset)
                offset += len(line)
        return result
    # Text positions preserve line boundaries for other encodings and CRLF.
    with open(file, encoding=encoding) as f:
        while True:
            position = f.tell()
            if not f.readline():
                break
            result.append(position)
    return result


def get_element_lines(routefilename, verbose, encoding):
    # [(depart, line_index_where_element_starts, line_index_where_element_ends), ...]
    if verbose:
        print("Parsing %s for line indices and departs" % routefilename)
    result = []
    parser = make_parser()
    parser.setContentHandler(RouteHandler(result))
    with open(routefilename, encoding=encoding) as routefile:
        parser.parse(routefile)
    if verbose:
        print("  found %s items" % len(result))
    return result


def copy_elements(routefilename, outfilename, element_lines, line_offsets, verbose, encoding):
    if verbose:
        print("Copying elements from %s to %s sorted by departure" % (
            routefilename, outfilename))
    with open(routefilename, encoding=encoding) as routefile, \
            sumolib.openz(os.path.abspath(outfilename), 'w', encoding=encoding) as outfile:
        # copy header
        for line in routefile:
            outfile.write(line)
            # find start of the route file but ignore option in header comment
            if '<routes' in line and 'value=' not in line:
                break
        for _, start, end in element_lines:
            # convert from 1-based to 0-based indices
            routefile.seek(line_offsets[start - 1])
            for __ in range(end - start + 1):
                outfile.write(routefile.readline())
        outfile.write('</routes>')


def main(args=None):
    options = get_options(args=args)
    encoding = _get_xml_encoding(options.routefile)
    if options.big:
        line_offsets = create_line_index(options.routefile, options.verbose, encoding)
        element_lines = sorted(get_element_lines(options.routefile, options.verbose, encoding))
        copy_elements(options.routefile, options.outfile, element_lines, line_offsets, options.verbose, encoding)
    else:
        with open(options.routefile, encoding=encoding) as routefile, \
                sumolib.openz(os.path.abspath(options.outfile), 'w', encoding=encoding) as outfile:
            # Copy the prologue. Keep a UTF-16 BOM when the root is on the first line.
            for line in routefile:
                if line.lstrip("\ufeff").startswith(("<routes", "<additional")):
                    if line.startswith("\ufeff"):
                        outfile.write("\ufeff")
                    break
                outfile.write(line)
            sort_departs(routefile, outfile, options.verbose)


if __name__ == "__main__":
    main()
