#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2009-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    xmlnodes_applyOffset.py
# @author  Daniel Krajzewicz
# @author  Michael Behrisch
# @date    2009-08-01

"""
Applies a given offset to coordinates in an XML node file.
The results are written into <XMLNODES>.mod.xml.
Call: xmlnodes_applyOffset.py <XMLNODES> <X-OFFSET> <Y-OFFSET>
"""
from __future__ import absolute_import
from __future__ import print_function

import os
import sys
from xml.sax import saxutils, make_parser, handler

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sumolib.options import ArgumentParser  # noqa


class XMLNodesReader(handler.ContentHandler):

    def __init__(self, outFileName, xoff, yoff):
        self._out = open(outFileName, 'w')
        self._xoff = xoff
        self._yoff = yoff

    def endDocument(self):
        self._out.close()

    def startElement(self, name, attrs):
        self._out.write('<' + name)
        for (key, value) in attrs.items():
            if key == "x":
                self._out.write(
                    ' %s="%s"' % (key, saxutils.escape(str(float(value) + self._xoff))))
            elif key == "y":
                self._out.write(
                    ' %s="%s"' % (key, saxutils.escape(str(float(value) + self._yoff))))
            else:
                self._out.write(' %s="%s"' % (key, saxutils.escape(value)))
        self._out.write('>')

    def endElement(self, name):
        self._out.write('</' + name + '>')

    def characters(self, content):
        self._out.write(saxutils.escape(content))

    def ignorableWhitespace(self, content):
        self._out.write(content)

    def processingInstruction(self, target, data):
        self._out.write('<?%s %s?>' % (target, data))


def main():
    options = ArgumentParser(description="Shift the coordinates in a node file.")
    options.add_argument("nodes", type=options.file, category="input", metavar="XMLNODES",
                         help="Node file to shift")
    options.add_argument("xoffset", type=float, metavar="X-OFFSET", help="Offset to add to every x coordinate")
    options.add_argument("yoffset", type=float, metavar="Y-OFFSET", help="Offset to add to every y coordinate")
    argv = sys.argv[1:]
    if len(argv) >= 3 and not argv[0].startswith("-"):
        try:
            float(argv[1])
            float(argv[2])
        except ValueError:
            pass
        else:
            # Preserve bare negative exponents in the original positional invocation.
            argv = argv[3:] + ["--"] + argv[:3]
    args = options.parse_args(argv)

    parser = make_parser()
    reader = XMLNodesReader(args.nodes + ".mod.xml", args.xoffset, args.yoffset)
    parser.setContentHandler(reader)
    parser.parse(args.nodes)


if __name__ == "__main__":
    main()
