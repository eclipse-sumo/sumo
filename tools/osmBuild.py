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

# @file    osmBuild.py
# @author  Daniel Krajzewicz
# @author  Jakob Erdmann
# @author  Michael Behrisch
# @date    2009-08-01

from __future__ import absolute_import

import os
import subprocess
import sumolib


SUMO_HOME = os.environ.get("SUMO_HOME", os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
vclassRemove = {"passenger": ["--keep-edges.by-vclass", "passenger"],
                "publicTransport": ["--keep-edges.by-vclass", "passenger,bus,tram,rail_urban,subway,cable_car,rail"],
                "road": ["--remove-edges.by-vclass", "tram,rail_urban,subway,cable_car,rail_electric,bicycle,pedestrian"],  # noqa
                "all": []}
possibleVClassOptions = '|'.join(vclassRemove.keys())

DEFAULT_NETCONVERT_OPTS = ('--geometry.remove,--ramps.guess,--junctions.join,'
                           '--tls.guess-signals,--tls.discard-simple,--tls.join,--output.original-names,'
                           '--output.street-names')


optParser = sumolib.options.ArgumentParser(description="Import a OpenStreetMap file into SUMO")
optParser.add_argument("-p", "--prefix", category="processing", default="osm", help="for output file")
# don't know whether area or bbox call was used
optParser.add_argument("-f", "--osm-file", category="input", help="full name of the osm file to import")
optParser.add_argument("-m", "--typemap", category="input",
                       help="typemap file for the extraction of colored areas (optional)")
optParser.add_argument("--netconvert-typemap", category="input", help="typemap files for netconverter (optional)")
optParser.add_argument("-o", "--oldapi-prefix",
                       help="prefix that was used for retrieval with the old API")
optParser.add_argument("-t", "--tiles", category="processing", type=int, default=1,
                       help="number of tiles used for retrieving OSM-data via the old api")
optParser.add_argument("--vehicle-classes", category="processing", default='all',
                       help="[(%s)]extract network for a reduced set of vehicle classes" % possibleVClassOptions)
optParser.add_argument("-d", "--output-directory", category="output", default=os.getcwd(),
                       help="directory in which to put the output files")
optParser.add_argument("-n", "--netconvert-options", category="processing",
                       default=DEFAULT_NETCONVERT_OPTS, help="comma-separated options for netconvert")
optParser.add_argument("--pedestrians", category="processing", action="store_true",
                       default=False, help="add pedestrian infrastructure to the network")
optParser.add_argument("-y", "--polyconvert-options", category="processing",
                       default="-v,--osm.keep-full-type", help="comma-separated options for polyconvert")
optParser.add_argument("-z", "--gzip", action="store_true", category="processing",
                       default=False, help="save gzipped network")
optParser.add_argument("--taz-output", category="output",
                       help="save administrative districts and their edges to a SUMO TAZ file")
optParser.add_argument("--taz-admin-level", category="processing", type=int,
                       help="OpenStreetMap admin_level for --taz-output")
optParser.add_argument("-v", "--verbose", category="processing", action="store_true",
                       default=False, help="enable verbose netconvert output")


def getRelative(dirname, option):
    ld = len(dirname)
    if option[:ld] == dirname:
        return option[ld+1:]
    else:
        return option


def build(args=None, bindir=None):
    options = optParser.parse_args(args=args)

    if ((options.oldapi_prefix and options.osm_file) or
            not (options.oldapi_prefix or options.osm_file)):
        optParser.error(
            "exactly one of the options --osm-file and --oldapi-prefix must be supplied")
    if options.typemap and not os.path.isfile(options.typemap.replace("${SUMO_HOME}", SUMO_HOME)):
        # fail early because netconvert may take a long time
        optParser.error('typemap file "%s" not found' % options.typemap)
    if options.vehicle_classes not in vclassRemove:
        optParser.error('invalid vehicle class "%s" given' % options.vehicle_classes)
    if not os.path.isdir(options.output_directory):
        optParser.error('output directory "%s" does not exist' %
                        options.output_directory)

    if bool(options.taz_output) != (options.taz_admin_level is not None):
        optParser.error("--taz-output and --taz-admin-level are required together")
    if options.taz_admin_level is not None and options.taz_admin_level <= 0:
        optParser.error("--taz-admin-level must be positive")
    if options.taz_output:
        try:
            from sumolib.osm import writeDistricts
        except ImportError as error:
            optParser.error("OSM district export requires shapely and rtree (%s)" % error)

    netconvert = sumolib.checkBinary('netconvert', bindir)
    polyconvert = sumolib.checkBinary('polyconvert', bindir)

    netconvertOpts = [netconvert]
    if options.pedestrians:
        netconvertOpts += ['--sidewalks.guess', '--crossings.guess']
    if options.netconvert_typemap:
        netconvertOpts += ["-t", options.netconvert_typemap]
    netconvertOpts += options.netconvert_options.strip().split(',') + ['--osm-files']
    polyconvertOpts = ([polyconvert] + options.polyconvert_options.strip().split(',') +
                       ['--type-file', options.typemap, '--osm-files'])

    prefix = options.oldapi_prefix
    if prefix:  # used old API
        num = options.tiles
        osm_files = ",".join(["%s%s_%s.osm.xml" % (prefix, i, num)
                              for i in range(num)])
    else:  # used new API
        osm_files = options.osm_file
        prefix = os.path.basename(options.osm_file).replace('.osm.xml', '')
    if options.taz_output:
        osm_files = ",".join(os.path.abspath(path) for path in osm_files.split(","))
    netconvertOpts.append(osm_files)
    polyconvertOpts.append(osm_files)

    if options.prefix:
        prefix = options.prefix

    netfile = prefix + '.net.xml'
    if options.gzip:
        netfile += ".gz"
    netconvertOpts += vclassRemove[options.vehicle_classes] + ["-o", netfile]

    # write config
    cfg = prefix + ".netccfg"
    # use relative paths where possible
    netconvertOpts = [getRelative(options.output_directory, o) for o in netconvertOpts]
    run = subprocess.check_call if options.taz_output else subprocess.call
    if options.taz_output:
        net_path = os.path.join(options.output_directory, netfile)
        taz_path = os.path.join(options.output_directory, options.taz_output)
        reserved = osm_files.split(",") + [net_path, os.path.join(options.output_directory, cfg)]
        if options.typemap:
            reserved.append(os.path.join(options.output_directory, options.typemap.replace("${SUMO_HOME}", SUMO_HOME)))
            reserved.append(os.path.join(options.output_directory, prefix + ".polycfg"))
            polyfile = prefix + (".poly.xml.gz" if options.gzip else ".poly.xml")
            reserved.append(os.path.join(options.output_directory, polyfile))
        if options.netconvert_typemap:
            reserved.extend(os.path.join(options.output_directory, path.replace("${SUMO_HOME}", SUMO_HOME))
                            for path in options.netconvert_typemap.split(","))
        if os.path.realpath(taz_path) in {os.path.realpath(name) for name in reserved}:
            optParser.error("choose a TAZ output file different from the other input or output files")
    run(netconvertOpts + ["--save-configuration", cfg], cwd=options.output_directory)
    run([netconvert, "-c", cfg], cwd=options.output_directory)

    if options.taz_output:
        try:
            writeDistricts(net_path, osm_files.split(","), options.taz_admin_level, taz_path)
        except (OSError, RuntimeError, ValueError) as error:
            optParser.error(str(error))

    if options.typemap:
        # write config
        cfg = prefix + ".polycfg"
        polyconvertOpts += ["-n", netfile, "-o", prefix + '.poly.xml']
        if options.gzip:
            polyconvertOpts[-1] += ".gz"
        # use relative paths where possible
        polyconvertOpts = [getRelative(options.output_directory, o) for o in polyconvertOpts]
        subprocess.call(polyconvertOpts + ["--save-configuration", cfg], cwd=options.output_directory)
        subprocess.call([polyconvert, "-c", cfg], cwd=options.output_directory)


if __name__ == "__main__":
    build()
