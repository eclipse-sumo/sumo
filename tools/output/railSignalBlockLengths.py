#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2012-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    railSignalBlockLengths.py
# @author  Mark Colley

"""Report forward rail signal blocks above a chosen length."""

import csv
from decimal import Decimal
from math import isfinite
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from xml.sax import SAXException

sys.path.append(str(Path(__file__).resolve().parent.parent))
import sumolib  # noqa
from sumolib.files import selection  # noqa


def rail_signals(block_file):
    with sumolib.openz(str(block_file), "rb") as source:
        events = ET.iterparse(source, events=("start", "end"))
        _, root = next(events)
        if root.tag != "railsignal-block-output":
            raise ValueError("expected an output file produced by --railsignal-block-output")
        depth = 1
        for event, element in events:
            if event == "start":
                depth += 1
            else:
                if depth == 2:
                    if element.tag == "railSignal":
                        yield element
                    root.clear()
                depth -= 1


def forward_lanes(net, driveway, ids):
    for lane_id in ids:
        try:
            lane = net.getLane(lane_id)
            if lane.getID() != lane_id:
                raise KeyError(lane_id)
        except (KeyError, IndexError, ValueError) as error:
            raise ValueError("unknown lane '%s' in driveway '%s'" % (lane_id, driveway)) from error
        yield lane


def find_long_blocks(net, block_file, max_length):
    rows = []
    selected_edges = set()
    threshold = Decimal(str(max_length))
    for signal in rail_signals(block_file):
        for link in signal.findall("link"):
            for driveway in link.findall("driveWay"):
                forward = driveway.find("forward")
                if forward is None:
                    continue
                ids = forward.get("lanes", "").split()
                lanes = list(forward_lanes(net, driveway.get("id"), ids))
                length = sum(Decimal(str(lane.getLength())) for lane in lanes)
                if length > threshold:
                    rows.append((signal.get("id"), link.get("linkIndex"), driveway.get("id"), length, ids))
                    selected_edges.update(lane.getEdge().getID() for lane in lanes
                                          if lane.getEdge().getFunction() == "")
    rows.sort(key=lambda row: (-row[3], row[0], row[1], row[2]))
    return rows, selected_edges

def main():
    parser = sumolib.options.ArgumentParser(description=__doc__)
    parser.add_argument("-n", "--net-file", required=True, type=Path, category="input",
                        help="SUMO network used to generate the block output")
    parser.add_argument("--block-file", required=True, type=Path, category="input",
                        help="SUMO output from --railsignal-block-output")
    parser.add_argument("--max-length", required=True, type=float, category="processing",
                        help="report forward blocks longer than this length in meters")
    parser.add_argument("-o", "--output-file", required=True, type=Path, category="output",
                        help="write the driveway lengths and forward lanes to CSV")
    parser.add_argument("--selection-output", type=Path, category="output",
                        help="write the reported network edges as a Netedit selection")
    options = parser.parse_args()
    if not isfinite(options.max_length) or options.max_length <= 0:
        parser.error("--max-length must be positive and finite")
    inputs = {options.net_file.resolve(), options.block_file.resolve()}
    if options.output_file.resolve() in inputs:
        parser.error("choose a report file different from the inputs")
    if options.selection_output and options.selection_output.resolve() in inputs | {options.output_file.resolve()}:
        parser.error("choose a selection file different from the report and inputs")
    try:
        net = sumolib.net.readNet(str(options.net_file), withInternal=True, withConnections=False, withFoes=False)
        rows, selected_edges = find_long_blocks(net, options.block_file, options.max_length)
        with sumolib.openz(str(options.output_file), "w", encoding="utf-8") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(("signal", "linkIndex", "driveway", "length_m", "lanes"))
            for signal, link, driveway, length, lanes in rows:
                writer.writerow((signal, link, driveway, format(length, ".2f"), " ".join(lanes)))
        if options.selection_output:
            with sumolib.openz(str(options.selection_output), "w", encoding="utf-8") as output:
                selection.writeTyped(output, "edge", sorted(selected_edges))
    except (OSError, ValueError, ET.ParseError, SAXException) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
