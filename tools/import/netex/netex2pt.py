#!/usr/bin/env python3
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

# @file    netex2pt.py
# @author  Eclipse SUMO contributors
# @date    2026-12-14

"""
Maps NeTEx (CEN/TS 16614) public transport data to a given SUMO network,
generating routes, stops, and vehicles.
"""

from __future__ import print_function
from __future__ import absolute_import

import os
import sys

sys.path += [
    os.path.join(os.environ["SUMO_HOME"], "tools"),
    os.path.join(os.environ["SUMO_HOME"], "tools", "import", "gtfs"),
    os.path.join(os.environ["SUMO_HOME"], "tools", "import", "netex"),
]
import sumolib  # noqa
import gtfs2fcd  # noqa
import gtfs2pt  # noqa
import netexutils  # noqa


def get_options(args=None):
    ap = gtfs2fcd.add_options(
        add_input_group=False,
        default_region="netex",
        description="Maps NeTEx public transport data to a given SUMO network, generating routes, stops and vehicles",
        include_fcd=False,
        source_label="NeTEx",
    )
    ap.add_argument(
        "--netex",
        category="input",
        required=True,
        type=ap.file_list,
        help="NeTEx input XML file, .xml.gz, .zip archive, directory, or comma-separated list of files (mandatory)",
    )
    ap.add_argument(
        "--netex-dialect",
        dest="netexDialect",
        category="input",
        choices=list(netexutils.SUPPORTED_DIALECTS),
        help="NeTEx national dialect [NL|NORD|FR|CEN] (auto-detected when omitted)",
    )
    ap.add_argument(
        "--schema",
        category="input",
        dest="schema",
        type=ap.file,
        help="validate NeTEx input against a local XML schema (requires lxml)",
    )
    ap.add_argument(
        "--no-validate",
        action="store_true",
        default=False,
        dest="noValidate",
        category="input",
        help="disable XML schema validation",
    )
    ap.add_argument(
        "--use-netex-stopids",
        action="store_true",
        default=False,
        category="input",
        help="use stop identifiers from NeTEx for readability",
    )
    gtfs2pt.add_mapping_options(ap, include_gtfs_only=False)

    options = ap.parse_args(args)
    return gtfs2pt.check_mapping_options(options)


def _compute_network_bbox(net, radius):
    (x0, y0), (x1, y1) = net.getBBoxXY()
    corners = [
        net.convertXY2LonLat(x0 - radius, y0 - radius),
        net.convertXY2LonLat(x1 + radius, y0 - radius),
        net.convertXY2LonLat(x0 - radius, y1 + radius),
        net.convertXY2LonLat(x1 + radius, y1 + radius),
    ]
    lons = [c[0] for c in corners]
    lats = [c[1] for c in corners]
    return [min(lons), min(lats), max(lons), max(lats)]


def main(options):
    noIntNet = gtfs2pt.ensureNoInternal(options)

    if options.verbose:
        print("Loading net")
    orignet = sumolib.net.readNet(options.network, maxcache=options.maxcache)
    net = orignet if noIntNet == options.network else sumolib.net.readNet(noIntNet)

    if not options.bbox:
        options.bbox = _compute_network_bbox(net, options.radius)
    else:
        options.bbox = [float(coord) for coord in options.bbox.split(",")]

    fixedStops = {}
    stopLookup = gtfs2pt.StopLookup(options.stops, net)
    if options.patchedStops:
        for stop in sumolib.xml.parse(options.patchedStops, ("busStop", "trainStop")):
            fixedStops[stop.id] = stop

    full_data_merged = netexutils.load_netex(options)
    gtfs2pt.process_merged_data(
        options,
        full_data_merged,
        orignet,
        net,
        noIntNet,
        fixedStops,
        stopLookup,
        source_label="NeTEx",
        param_prefix="netex",
        script_name=os.path.basename(__file__),
    )


if __name__ == "__main__":
    try:
        main(get_options())
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print("Error: %s" % exc, file=sys.stderr)
        sys.exit(1)
