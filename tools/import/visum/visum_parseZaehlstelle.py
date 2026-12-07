#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    visum_parseZaehlstelle.py
# @author  Daniel Krajzewicz
# @author  Michael Behrisch
# @date    2008-11-30

"""

This script reads "Zaehlstellen" from a given VISUM-network
 and projects them onto a given SUMO-network.
The parsed "Zaehlstellen" are written as POIs.
"""
from __future__ import absolute_import
from __future__ import print_function

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))
import sumolib  # noqa

# MAIN
if __name__ == '__main__':
    op = sumolib.options.ArgumentParser()
    op.add_option("sumoNet", category="input", type=op.file,
                  help="provide the SUMO net file including the path")
    op.add_option("vissumNet", category="input", type=op.file,
                  help="provide the vissum net file including the path")
    op.add_option("output", category="output", type=op.file,
                  help="provide the output file name including the path")
    args = op.parse_args()

    print("Reading net...")
    net = sumolib.net.readNet(args.sumoNet)

    print("Reading VISUM...")
    with sumolib.openz(args.vissumNet, encoding="latin1") as fd, sumolib.openz(args.output, "w") as fdo:
        fdo.write("<pois>\n")
        parsingCounts = False
        lastKnown = 0
        for line in fd:
            if parsingCounts:
                if line[0] == '*' or line[0] == '$' or line.find(";") < 0:
                    parsingCounts = False
                else:
                    line = line.rstrip("\r\n")
                    print(line)
                    vals = line.split(";")
                    poiID = vals[0] + ";" + vals[1]
                    fromNode = vals[3]
                    strID = vals[5]
                    rest = ";".join(vals[lastKnown + 1:]).strip()
                    me = None
                    if net.hasNode(fromNode):
                        fN = net.getNode(fromNode)
                        for e in fN.getOutgoing():
                            if e.getID() == strID or e.getID() == "-" + strID:
                                me = e
                    if me is None:
                        print("Not found " + line)
                    else:
                        p = me.getLength() * float(vals[6])
                        fdo.write(
                            '    <poi id="%s" type="%s" lane="%s_0" pos="%s" color="0,1,0" values="%s" layer="1"/>\n'
                            % (poiID, vals[7], me.getID(), p, rest)
                        )

            if line.upper().startswith("$ZAEHLSTELLE:"):
                parsingCounts = True
                lastKnown = [c.upper() for c in line.strip().split(";")].index("ISTINAUSWAHL")
        fdo.write("</pois>\n")
