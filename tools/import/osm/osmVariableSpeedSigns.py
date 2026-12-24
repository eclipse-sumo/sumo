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

# @file    osmVariableSpeedSigns.py
# @author  Mark Colley

"""Convert daily OpenStreetMap conditional speed limits to variable speed signs."""

from math import isfinite
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax import SAXException

import sumolib
from sumolib.net.lane import SUMO_ROAD_MOTOR_CLASSES


DAY = 24 * 60 * 60
OSM_EDGE_ID = re.compile(r"(-?)([1-9][0-9]*)(?:#[0-9]+)?\Z")
CONDITION = re.compile(r"\s*([0-9]+(?:\.[0-9]+)?)\s*(km/h|mph)?\s*@\s*(?:\(([^()]*)\)|([^()]*))")
CLOCK_RANGE = re.compile(r"\s*([0-9]{2}:[0-9]{2})\s*-\s*([0-9]{2}:[0-9]{2})\s*")
CONDITIONAL_TAGS = {"maxspeed:conditional", "maxspeed:forward:conditional", "maxspeed:backward:conditional"}
SUPPORTED_SPEED_TAGS = CONDITIONAL_TAGS | {"maxspeed:forward", "maxspeed:backward", "maxspeed:type",
                                          "maxspeed:advisory", "maxspeed:variable"}


def seconds(clock):
    hour, minute = map(int, clock.split(":"))
    time = hour * 3600 + minute * 60
    if minute >= 60 or time > DAY:
        raise ValueError("invalid clock time")
    return time


def daily_rules(value):
    rules = []
    for clause in value.split(";"):
        matched = CONDITION.fullmatch(clause.strip())
        if not matched:
            raise ValueError("expected a positive speed and a daily clock range")
        speed = float(matched[1]) * (0.44704 if matched[2] == "mph" else 1 / 3.6)
        if not isfinite(speed) or speed <= 0:
            raise ValueError("expected a positive finite speed")
        for window in (matched[3] if matched[3] is not None else matched[4]).split(","):
            clocks = CLOCK_RANGE.fullmatch(window)
            if not clocks:
                raise ValueError("expected a daily clock range")
            start, stop = map(seconds, clocks.groups())
            if start == DAY or start == stop:
                raise ValueError("invalid clock range")
            if start < stop:
                rules.append((start, stop, speed))
            else:
                rules.append((start, DAY, speed))
                if stop > 0:
                    rules.append((0, stop, speed))
    return rules


def direction_rules(tags, direction):
    general = "maxspeed:conditional"
    specific = "maxspeed:" + direction
    keys = [] if specific in tags else [general]
    keys.append(specific + ":conditional")
    return [rule for key in keys if key in tags for rule in daily_rules(tags[key])]


def way_schedules(way, tags):
    if any(key.startswith("maxspeed:") and key not in SUPPORTED_SPEED_TAGS for key in tags):
        print("Warning: Skipping speed limits on OSM way '%s'. Found an unsupported speed qualifier." %
              way, file=sys.stderr)
        return
    for sign, direction in (("", "forward"), ("-", "backward")):
        try:
            yield (sign, way), direction_rules(tags, direction)
        except ValueError as error:
            print("Warning: Skipping %s speed limits on OSM way '%s'. %s." %
                  (direction, way, str(error).capitalize()), file=sys.stderr)


def read_schedules(path):
    schedules = {}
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
                        if "highway" in tags and CONDITIONAL_TAGS.intersection(tags):
                            schedules.update(way_schedules(element.get("id"), tags))
                    root.clear()
                depth -= 1
    return schedules

def schedule_steps(rules, end):
    boundaries = {0}
    boundaries.update(time for start, stop, _ in rules for time in (start, stop) if time < DAY)
    daily = [(time, next((speed for start, stop, speed in reversed(rules) if start <= time < stop), -1))
             for time in sorted(boundaries)]
    previous = -1
    for day in range(0, end, DAY):
        for time, speed in daily:
            if day + time >= end:
                break
            if speed != previous:
                yield day + time, speed
                previous = speed
    if previous != -1:
        yield end, -1


def write_signs(output, network, schedules, end):
    for edge in sorted(network.getEdges(withInternal=False), key=lambda item: item.getID()):
        matched = OSM_EDGE_ID.fullmatch(edge.getID())
        if not matched or not schedules.get(matched.groups()):
            continue
        lanes = []
        for lane in edge.getLanes():
            if not SUMO_ROAD_MOTOR_CLASSES.intersection(lane.getPermissions()):
                continue
            origins = set(edge.getParam("origId", edge.getParam("origID", "")).split())
            origins.update(lane.getParam("origId", lane.getParam("origID", "")).split())
            if origins == {matched[2]}:
                lanes.append(lane.getID())
            else:
                print("Warning: Skipping lane '%s'. Expected one matching original OSM way." %
                      lane.getID(), file=sys.stderr)
        steps = list(schedule_steps(schedules[matched.groups()], end))
        if lanes and steps:
            output.write("    <variableSpeedSign id=%s lanes=%s>\n" %
                         (sumolib.xml.quoteattr("osmVSS_" + edge.getID()), sumolib.xml.quoteattr(" ".join(lanes))))
            for time, speed in steps:
                output.write('        <step time="%s" speed="%.8g"/>\n' % (time, speed))
            output.write("    </variableSpeedSign>\n")


def main():
    parser = sumolib.options.ArgumentParser(description=__doc__)
    parser.add_argument("--osm-file", required=True, type=Path, category="input",
                        help="local OpenStreetMap XML extract")
    parser.add_argument("--net-file", required=True, type=Path, category="input",
                        help="SUMO network imported with --output.original-names")
    parser.add_argument("-o", "--output-file", required=True, type=Path, category="output",
                        help="write the speed signs to a SUMO additional file")
    parser.add_argument("--end", type=int, default=DAY, category="time",
                        help="end of the schedule in seconds from the first day at midnight")
    options = parser.parse_args()
    if options.end <= 0:
        parser.error("--end must be positive")
    if options.output_file.resolve() in {options.osm_file.resolve(), options.net_file.resolve()}:
        parser.error("choose an output file different from the inputs")
    try:
        schedules = read_schedules(options.osm_file)
        network = sumolib.net.readNet(str(options.net_file), withConnections=False, withFoes=False)
        with sumolib.openz(str(options.output_file), mode="w", encoding="utf-8") as output:
            sumolib.xml.writeHeader(output, "$Id$", "additional", "additional_file.xsd", options=options)
            write_signs(output, network, schedules, options.end)
            output.write("</additional>\n")
    except (OSError, ValueError, ET.ParseError, SAXException) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
