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

# @file    railml_import.py
# @author  Michael Behrisch
# @author  Jakob Erdmann
# @date    2026-12-07

"""processing chain for importing a railML scenario
due to many data fields being optional in railML, heuristical post-processing is needed for correct track assignment and train routing

1. import infrastructure
2. import timetable and define trips with best-guess stop track assignment
3. compute routes
4. find sidings and mark preferred directional tracks
5. import timetable again with track assignment based on preferred directions 
"""

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

import railml_importInfrastructure
import railml_importTimetable

if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa

SUMO = sumolib.checkBinary("sumo")
PATCHPRIOS = os.path.join(os.environ['SUMO_HOME'], 'tools', 'net', 'patchRailPriorities.py')

def discardUnusedStops(stopFile, routeFile, outFile, verbose):
    """write a copy of stopFile that only contains the trainStops which are used in routeFile"""
    used = set()
    # duarouter writes train stops as busStop
    for attr in ("trainStop", "busStop"):
        for stop in sumolib.xml.parse_fast(routeFile, "stop", [attr]):
            used.add(getattr(stop, attr))
    tree = ET.parse(stopFile)
    root = tree.getroot()
    nRemoved = 0
    for stop in list(root.findall("trainStop")) + list(root.findall("busStop")):
        if stop.get("id") not in used:
            root.remove(stop)
            nRemoved += 1
    if verbose:
        print("Discarded %s unused trainStops (%s remain)" % (nRemoved, len(used)))
    ET.indent(tree)
    tree.write(outFile, encoding="utf-8", xml_declaration=True)
    return outFile


if __name__ == "__main__":

    infra_opts = railml_importInfrastructure.get_options(sys.argv[1:], True)
    infra_opts.bidi = True
    infra_opts.stopReversals = True
    if not railml_importInfrastructure.main(infra_opts):
        print("Error: Infrastructure data couldn't be imported as requested. "
              "Try the --verbose option to output more details on the failure.")
        sys.exit(1)

    vehroutes = infra_opts.basename + ".rou.xml"
    tt_opts = railml_importTimetable.get_options(sys.argv[1:] + ["-n", infra_opts.net, "-a", infra_opts.stp, "-o", vehroutes, "--write-routes"], True)
    prio_factor = 5 if tt_opts.rpFactor is None else tt_opts.rpFactor

    if not railml_importTimetable.main(tt_opts):
        print("Error: Timetable data couldn't be imported as requested. "
              "Try the --verbose option to output more details on the failure.")
        sys.exit(1)

    # compute preferred directions (new network)
    prioNet = sumolib.miscutils.getBaseName(infra_opts.net) + '_prios.net.xml'
    subprocess.call([sys.executable, PATCHPRIOS, "-n", infra_opts.net, "-s", infra_opts.stp, "-r", vehroutes, "-o", prioNet])

    # import timetable again
    vehroutes2 = infra_opts.basename + "2.rou.xml"
    tt_args2 = sys.argv[1:] + ["-n", prioNet, "-a", infra_opts.stp, "-o", vehroutes2, "--write-routes"]
    if tt_opts.rpFactor is None:
        tt_args2 += ['--priority-factor', str(prio_factor)]
    tt_opts2 = railml_importTimetable.get_options(tt_args2, True)
    railml_importTimetable.ROUTE_COSTS.clear()
    railml_importTimetable.main(tt_opts2)

    stopFile = infra_opts.stp
    if infra_opts.discardUnusedStops:
        stopFile = discardUnusedStops(infra_opts.stp, vehroutes2, infra_opts.basename + ".used.stop.xml",
                                      infra_opts.verbose)

    # write config
    for v in sumolib.xml.parse_fast(vehroutes2, "vehicle", ["depart"]):
        begin = v.depart
        break
    config = infra_opts.basename + ".sumocfg"
    subprocess.call([SUMO, "-C", config, "-n", prioNet,
                     "-a", ",".join([stopFile, vehroutes2]),
                     "-b", begin,
                     "--no-step-log",
                     "--human-readable-time",
                     "--time-to-teleport", "1800",
                     "--time-to-teleport.railsignal-deadlock", "300",
                     ])

    if "--run" in sys.argv:
        subprocess.call([SUMO, "-c", config, "-t", "--stop-output", "stopinfo.xml"])

