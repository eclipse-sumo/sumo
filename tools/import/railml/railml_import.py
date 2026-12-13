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
6. optionally filter the stops loaded by the final simulation
"""

import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import railml_importInfrastructure
import railml_importTimetable

if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa

SUMO = sumolib.checkBinary("sumo")
PATCHPRIOS = os.path.join(os.environ['SUMO_HOME'], 'tools', 'net', 'patchRailPriorities.py')

def write_used_stops(stop_file, route_file, output_file):
    used_stop_ids = set()
    for stop in sumolib.xml.parse(route_file, "stop"):
        for stop_type in ("busStop", "trainStop"):
            stop_id = stop.getAttributeSecure(stop_type)
            if stop_id is not None:
                used_stop_ids.add(stop_id)

    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    tree = ET.parse(stop_file, parser=parser)
    stops = tree.getroot()
    stops[:] = [stop for stop in stops
                if stop.tag not in ("busStop", "trainStop") or stop.get("id") in used_stop_ids]

    ET.indent(tree, space="    ")
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(output_file))) as tmpdir:
        temp_file = os.path.join(tmpdir, "stops.xml")
        with open(temp_file, "wb") as output:
            tree.write(output, encoding="UTF-8", xml_declaration=True)
            output.write(b"\n")
        os.replace(temp_file, output_file)


if __name__ == "__main__":

    op = sumolib.options.ArgumentParser(description="Import a railML scenario as a SUMO simulation")
    op.add_argument("--discard-unused-stops", action="store_true", category="output",
                    help="omit stops not used by the final train routes")
    op.add_argument("--run", action="store_true",
                    help="execute the scenario")
    op.add_argument("--date", category="input", default="first",
                     help="define the day(s) to import: 'YYYYMMDD', a range 'YYYYMMDD-YYYYMMDD', "
                     "'first' (first day), 'firstWeek' (up to seven days from the first day) or 'all' (mandatory)")
    try:
        options, remaining_args = op.parse_known_args()
    except (NotImplementedError, ValueError) as e:
        print(e, file=sys.stderr)
        sys.exit(1)

    infra_opts, remaining_args = railml_importInfrastructure.get_options(remaining_args, only_known=True)
    infra_opts.bidi = True
    infra_opts.stopReversals = True
    infra_opts.waypoints = True
    infra_opts.allParams = True

    if not railml_importInfrastructure.main(infra_opts):
        print("Error: Infrastructure data couldn't be imported as requested. "
              "Try the --verbose option to output more details on the failure.")
        sys.exit(1)

    # all options that are already consumed by importer.py or railml_importInfrastructure must be set again
    common_opts = infra_opts.infile + ["--date", options.date]
    if infra_opts.verbose:
        common_opts += ["-v"]
    if infra_opts.waypoints:
        common_opts += ["--waypoints"]

    vehroutes = infra_opts.basename + ".rou.xml"
    tt_Args = remaining_args + common_opts + ["-n", infra_opts.net, "-a", infra_opts.stp, "-o", vehroutes,
                               "--write-routes"]

    tt_opts = railml_importTimetable.get_options(tt_Args, True)
    tt_opts.waypoints = True
    prio_factor = 5 if tt_opts.rpFactor is None else tt_opts.rpFactor

    if not railml_importTimetable.main(tt_opts):
        print("Error: Timetable data couldn't be imported as requested. "
              "Try the --verbose option to output more details on the failure.", file=sys.stderr)
        sys.exit(1)

    # compute preferred directions (new network)
    prioNet = sumolib.miscutils.getBaseName(infra_opts.net) + '_prios.net.xml'
    if subprocess.call([sys.executable, PATCHPRIOS, "-n", infra_opts.net, "-s", infra_opts.stp,
                        "-r", vehroutes, "-o", prioNet]) != 0:
        sys.exit("Error: Could not assign preferred directions to the rail network.")

    # import timetable again
    vehroutes2 = infra_opts.basename + "2.rou.xml"
    tt_args2 = remaining_args + common_opts + ["-n", prioNet, "-a", infra_opts.stp, "-o", vehroutes2,
                               "--write-routes",
                               "--no-validate"]  # having warning on the first round is sufficient
    if tt_opts.rpFactor is None:
        tt_args2 += ['--priority-factor', str(prio_factor)]
    tt_opts2 = railml_importTimetable.get_options(tt_args2, True)
    tt_opts2.waypoints = True
    railml_importTimetable.ROUTE_COSTS.clear()
    if not railml_importTimetable.main(tt_opts2):
        sys.exit("Error: Could not route the final timetable on the updated rail network.")

    vehicle = next(sumolib.xml.parse_fast(vehroutes2, "vehicle", ["depart"]), None)
    if vehicle is None:
        sys.exit("Error: No routed trains in the final timetable.")
    begin = vehicle.depart
    stop_file = infra_opts.stp
    if options.discard_unused_stops:
        write_used_stops(infra_opts.stp, vehroutes2, stop_file)
    config = infra_opts.basename + ".sumocfg"
    if subprocess.call([SUMO, "-C", config, "-n", prioNet,
                        "-a", ",".join([stop_file, vehroutes2]),
                        "-b", begin,
                        "--no-step-log",
                        "--human-readable-time",
                        "--time-to-teleport", "1800",
                        "--time-to-teleport.railsignal-deadlock", "300"]) != 0:
        sys.exit("Error: Could not save the SUMO configuration.")

    if options.run:
        subprocess.call([SUMO, "-c", config, "-t", "--stop-output", "stopinfo.xml"])

