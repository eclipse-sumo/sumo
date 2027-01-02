#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2020-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    osmOverheadWires.py
# @author  Mark Colley

"""Export overhead wire segments from explicitly tagged OpenStreetMap ways."""

from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax import SAXException

import sumolib


OSM_EDGE_ID = re.compile(r"(-?)([1-9][0-9]*)(?:#[0-9]+)?\Z")
CONTACT_LINE_CLASSES = ("tram", "rail_urban", "rail", "rail_electric", "rail_fast", "subway", "monorail")


def read_wires(path):
    ways = {}
    with sumolib.openz(str(path), "rb") as source:
        events = ET.iterparse(source, events=("start", "end"))
        _, root = next(events)
        if root.tag != "osm":
            raise ValueError("%s is not an OpenStreetMap XML extract" % path)
        depth = 1
        for event, element in events:
            if event == "start":
                depth += 1
            else:
                if depth == 2:
                    if element.tag == "way" and element.get("action") != "delete":
                        tags = {tag.get("k"): tag.get("v") for tag in element.findall("tag")}
                        contact_line = "railway" in tags and tags.get("electrified") == "contact_line"
                        general = tags.get("trolley_wire")
                        forward = tags.get("trolley_wire:forward", general) == "yes"
                        backward = tags.get("trolley_wire:backward", general) == "yes"
                        if contact_line or forward or backward:
                            ways[element.get("id")] = contact_line, forward, backward
                    root.clear()
                depth -= 1
    return ways


def original_ids(edge, lane):
    edge_ids = edge.getParam("origId", edge.getParam("origID", ""))
    lane_ids = lane.getParam("origId", lane.getParam("origID", ""))
    return set(edge_ids.split() + lane_ids.split())


def find_wired_lanes(network, ways):
    wired_lanes = set()
    for edge in network.getEdges(withInternal=False):
        matched_id = OSM_EDGE_ID.fullmatch(edge.getID())
        if not matched_id or matched_id[2] not in ways:
            continue
        backwards = bool(matched_id[1])
        way = matched_id[2]
        rail, forward, backward = ways[way]
        trolley = backward if backwards else forward
        for wired, classes, name in ((rail, CONTACT_LINE_CLASSES, "contact line"), (trolley, ("bus",), "trolley wire")):
            if not wired:
                continue
            lanes = [lane for lane in edge.getLanes() if any(lane.allows(vclass) for vclass in classes)]
            if len(lanes) != 1:
                print("Warning: Skipping %s on edge '%s'. Found %s compatible lanes." %
                      (name, edge.getID(), len(lanes)), file=sys.stderr)
                continue
            if original_ids(edge, lanes[0]) != {way}:
                print("Warning: Skipping %s on edge '%s'. Expected one matching original OSM way." %
                      (name, edge.getID()), file=sys.stderr)
                continue
            wired_lanes.add(lanes[0].getID())
    return sorted(wired_lanes)


def main():
    parser = sumolib.options.ArgumentParser(description=__doc__)
    parser.add_argument("--osm-file", required=True, type=Path, category="input",
                        help="local OpenStreetMap XML extract")
    parser.add_argument("--net-file", required=True, type=Path, category="input",
                        help="SUMO network imported with --output.original-names")
    parser.add_argument("-o", "--output-file", required=True, type=Path, category="output",
                        help="write overhead wire segments to an additional file")
    options = parser.parse_args()
    if options.output_file.resolve() in {options.osm_file.resolve(), options.net_file.resolve()}:
        parser.error("choose an output file different from the inputs")
    try:
        ways = read_wires(options.osm_file)
        network = sumolib.net.readNet(str(options.net_file), withConnections=False, withFoes=False)
        lanes = find_wired_lanes(network, ways)
        with sumolib.openz(str(options.output_file), mode="w", encoding="utf-8") as output:
            sumolib.xml.writeHeader(output, "$Id$", "additional", "additional_file.xsd", options=options)
            for lane in lanes:
                output.write("    <overheadWireSegment id=%s lane=%s/>\n" %
                             (sumolib.xml.quoteattr("osmWire_" + lane), sumolib.xml.quoteattr(lane)))
            output.write("</additional>\n")
    except (OSError, ValueError, ET.ParseError, SAXException) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
