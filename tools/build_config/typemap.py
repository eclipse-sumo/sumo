#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2015-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    typemap.py
# @author  Michael Behrisch
# @date    2015-07-06

"""
This script rebuilds "src/netimport/typemap.h" and "src/polyconvert/pc_typemap.h", the files
representing the default typemaps.
It does this by parsing the data from the sumo data dir.
"""

from __future__ import print_function
from __future__ import absolute_import
import argparse
from os.path import dirname, exists, getmtime, join


def writeTypeMap(typemapFile, typemap):
    # there are some latin1 characters in the default visum typemap
    # but they seem to survive utf8 decoding / encoding just fine
    with open(typemapFile, 'w', encoding="utf8") as f:
        for format, mapFile in sorted(typemap.items()):
            print("const std::string %sTypemap =" % format, file=f)
            for line in open(mapFile, encoding="utf8"):
                print('"%s"' %
                      line.replace('"', r'\"').replace('\n', r'\n'), file=f)
            print(";", file=f)


def generateTypeMap(typemapFile, formats, suffix, force=False):
    typemapDataDir = join(dirname(__file__), '..', '..', 'data', 'typemap')
    typemap = {}
    maxTime = 0
    for format in formats:
        typemap[format] = join(typemapDataDir, format + suffix)
        if exists(typemap[format]):
            maxTime = max(maxTime, getmtime(typemap[format]))
    if force or not exists(typemapFile) or maxTime > getmtime(typemapFile):
        writeTypeMap(typemapFile, typemap)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("srcDir", nargs="?", default=join(dirname(__file__), '..', '..', 'src'))
    parser.add_argument("target", nargs="?", choices=("netconvert", "polyconvert"))
    args = parser.parse_args()
    # CMake tracks the input and generator timestamps for a single target.
    if args.target in (None, "netconvert"):
        generateTypeMap(join(args.srcDir, 'netimport', 'typemap.h'), ("opendrive", "osm", "visum"),
                        "Netconvert.typ.xml", force=args.target is not None)
    if args.target in (None, "polyconvert"):
        generateTypeMap(join(args.srcDir, 'polyconvert', 'pc_typemap.h'), ("navteq", "osm", "visum"),
                        "Polyconvert.typ.xml", force=args.target is not None)
