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

# @file    osmCheck.py
# @author  William Harrison Davis
# @date    2026-12-06

"""Check OpenStreetMap way tags for consistency, plausibility, and neighbor continuity prior to netconvert import."""

from collections import defaultdict
import csv
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa


ALL_CHECKS = ("lanes", "lane-tags", "turn-lanes", "plausibility", "neighbors")

NON_MOTOR_LANE_BASES = ("bicycle", "cycleway", "foot", "sidewalk", "parking")
ACCESS_LANE_BASES = {
    "access", "vehicle", "motor_vehicle", "motorcar", "hgv",
    "bus", "psv", "taxi", "motorcycle", "moped", "hov",
}
SINGLE_TOKEN_LANE_BASES = {"turn", "width", "maxspeed"} | ACCESS_LANE_BASES
KNOWN_TURN_TOKENS = {
    "", "none", "through", "left", "sharp_left", "slight_left",
    "right", "sharp_right", "slight_right", "reverse",
    "merge_to_left", "merge_to_right",
}
LEFT_TURN_TOKENS = {"left", "sharp_left", "slight_left"}
RIGHT_TURN_TOKENS = {"right", "sharp_right", "slight_right"}
STRAIGHT_TURN_TOKENS = {"", "none", "through"}

NAMED_SPEED_KMH = {
    "walk": 5.0,
    "at:urban": 50.0, "at:rural": 100.0, "at:trunk": 100.0, "at:motorway": 130.0,
    "au:urban": 50.0, "be:urban": 50.0, "be:zone": 30.0, "ch:urban": 50.0,
    "ch:rural": 80.0, "ch:trunk": 100.0, "ch:motorway": 120.0,
    "cz:urban": 50.0, "cz:rural": 90.0, "cz:trunk": 110.0, "cz:motorway": 130.0,
    "de:urban": 50.0, "de:rural": 100.0, "de:living_street": 10.0,
    "dk:urban": 50.0, "dk:rural": 80.0, "dk:motorway": 130.0,
    "es:urban": 50.0, "es:rural": 90.0, "es:motorway": 120.0,
    "fr:urban": 50.0, "fr:rural": 80.0, "fr:trunk": 110.0, "fr:motorway": 130.0,
    "gb:nsl_single": 96.56, "gb:nsl_dual": 112.65, "gb:motorway": 112.65,
    "it:urban": 50.0, "it:rural": 90.0, "it:trunk": 110.0, "it:motorway": 130.0,
    "nl:urban": 50.0, "nl:rural": 80.0, "nl:trunk": 100.0, "nl:motorway": 130.0,
    "pl:urban": 50.0, "pl:rural": 90.0, "pl:trunk": 120.0, "pl:motorway": 140.0,
    "ru:urban": 60.0, "ru:rural": 90.0, "ru:motorway": 110.0,
    "se:urban": 50.0, "se:rural": 70.0, "se:motorway": 110.0,
}

CAR_EXCLUDED_HIGHWAYS = {
    "footway", "pedestrian", "path", "bridleway", "cycleway",
    "steps", "step", "stairs", "track", "busway", "bus_guideway",
    "construction", "proposed", "raceway",
}

# Default lanes per direction matching OSM conventions and data/typemap/osmNetconvert.typ.xml
TWO_LANE_PER_DIR_HIGHWAYS = {"motorway", "trunk", "primary"}
SPEED_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)\s*(km/h|kmh|kph|mph|knots)?$", re.IGNORECASE)
ZONE_RE = re.compile(r"^[a-z]{2}:(?:zone[:_]?)?([0-9]+(?:\.[0-9]+)?)$", re.IGNORECASE)
WIDTH_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)\s*(m|ft|'|cm)?$", re.IGNORECASE)


def default_total_lanes(highway, is_oneway):
    per_dir = 2 if highway in TWO_LANE_PER_DIR_HIGHWAYS else 1
    return per_dir if is_oneway else per_dir * 2


def get_options(args=None):
    ap = sumolib.options.ArgumentParser(
        description="Check OSM way tags for consistency, plausibility, and neighbor continuity"
    )
    ap.add_argument("-f", "--osm-files", category="input", type=ap.file_list, required=True,
                    help="Comma-separated list of OSM files (.osm, .osm.xml, .osm.xml.gz)")
    ap.add_argument("--checks", category="processing", default=",".join(ALL_CHECKS),
                    help="Comma-separated checks to run (choices: %s)" % ",".join(ALL_CHECKS))
    ap.add_argument("--min-lane-width", category="processing", type=float, default=2.0,
                    help="Minimum plausible per-lane width in meters")
    ap.add_argument("--max-lane-width", category="processing", type=float, default=6.0,
                    help="Maximum plausible per-lane width in meters")
    ap.add_argument("--max-residential-lanes", category="processing", type=int, default=3,
                    help="Maximum plausible total lanes on highway=residential")
    ap.add_argument("--max-residential-speed", category="processing", type=float, default=99.9,
                    help="Maximum plausible speed (km/h) on highway=residential")
    ap.add_argument("--min-motorway-lanes", category="processing", type=int, default=2,
                    help="Minimum plausible lanes on highway=motorway")
    ap.add_argument("--max-highway-lanes", category="processing", type=int, default=10,
                    help="Maximum plausible total lanes on any highway")
    ap.add_argument("--max-highway-speed", category="processing", type=float, default=200.0,
                    help="Maximum plausible speed (km/h) on any highway")
    ap.add_argument("--csv-output", category="output", type=ap.file,
                    help="Write findings to a CSV file")
    ap.add_argument("--json-output", category="output", type=ap.file,
                    help="Write findings to a JSON file")
    ap.add_argument("--selection-output", category="output", type=ap.file,
                    help="Write netedit edge selection file for flagged ways")
    ap.add_argument("--fail-on-warning", category="processing", action="store_true", default=False,
                    help="Exit with non-zero status when any issue is found")
    return ap.parse_args(args=args)


def parse_int(val):
    if val is None:
        return None
    try:
        return int(val.strip())
    except ValueError:
        return None


def parse_bus_lanes(val):
    if val is None:
        return 0
    v = val.strip().lower()
    if v == "yes":
        return 1
    if v in ("no", "none"):
        return 0
    n = parse_int(v)
    return n if n is not None and n > 0 else 0


def parse_speed_kmh(val):
    if not val:
        return None
    v = val.strip().lower()
    if v in ("none", "no", "signals", "variable", "implicit", "default", "nan"):
        return None
    if v in NAMED_SPEED_KMH:
        return NAMED_SPEED_KMH[v]
    zm = ZONE_RE.match(v)
    if zm:
        return float(zm.group(1))
    sm = SPEED_RE.match(v)
    if sm:
        num = float(sm.group(1))
        unit = (sm.group(2) or "km/h").lower()
        if unit == "mph":
            return num * 1.609344
        if unit == "knots":
            return num * 1.852
        return num
    return None


def parse_width_m(val):
    if not val:
        return None
    m = WIDTH_RE.match(val.strip())
    if not m:
        return None
    num = float(m.group(1))
    unit = (m.group(2) or "m").lower()
    if unit in ("ft", "'"):
        return num * 0.3048
    if unit == "cm":
        return num / 100.0
    return num


def classify_oneway(tags, highway):
    ow = tags.get("oneway", "").strip().lower()
    if ow in ("yes", "true", "1"):
        return True, False
    if ow in ("-1", "reverse"):
        return False, True
    if ow in ("no", "false", "0"):
        return False, False
    if tags.get("junction", "").strip().lower() in ("roundabout", "circular"):
        return True, False
    if highway in ("motorway", "motorway_link"):
        return True, False
    return False, False


def is_non_motor_lane_base(base):
    if not base or base in NON_MOTOR_LANE_BASES:
        return True
    for prefix in NON_MOTOR_LANE_BASES:
        if base.startswith(prefix + ":"):
            return True
    return base.endswith(":bicycle") or base.endswith(":foot")


def load_highway_ways(osm_files):
    ways = []
    seen = set()
    for path in osm_files:
        with sumolib.openz(path, "rb") as fh:
            for _, elem in ET.iterparse(fh, events=("end",)):
                if elem.tag == "way":
                    wid = elem.attrib.get("id")
                    if wid and wid not in seen and elem.attrib.get("action") != "delete":
                        tags = {}
                        first_nd = None
                        last_nd = None
                        for child in elem:
                            if child.tag == "tag":
                                k = child.attrib.get("k")
                                if k is not None:
                                    tags[k] = child.attrib.get("v", "")
                            elif child.tag == "nd":
                                ref = child.attrib.get("ref")
                                if ref is not None:
                                    if first_nd is None:
                                        first_nd = ref
                                    last_nd = ref
                        if "highway" in tags and first_nd is not None:
                            seen.add(wid)
                            ways.append((wid, first_nd, last_nd, tags))
                    elem.clear()
                elif elem.tag == "node":
                    elem.clear()
    return ways


def check_way(wid, tags, enabled, opts, findings):
    hw = tags.get("highway", "")
    explicit_oneway, reverse_oneway = classify_oneway(tags, hw)
    is_oneway = explicit_oneway or reverse_oneway
    car_accessible = (
        hw not in CAR_EXCLUDED_HIGHWAYS
        and tags.get("motor_vehicle", "").strip().lower() != "no"
        and tags.get("vehicle", "").strip().lower() != "no"
        and tags.get("access", "").strip().lower() != "no"
    )

    def add(category, code, msg):
        if category in enabled:
            findings.append({
                "way_id": wid,
                "category": category,
                "code": code,
                "highway": hw,
                "message": msg,
            })

    total_lanes = parse_int(tags.get("lanes"))
    fwd_lanes = parse_int(tags.get("lanes:forward"))
    bwd_lanes = parse_int(tags.get("lanes:backward"))
    both_ways_lanes = parse_int(tags.get("lanes:both_ways")) or 0
    bus_fwd = max(parse_bus_lanes(tags.get("lanes:bus:forward")), parse_bus_lanes(tags.get("lanes:psv:forward")))
    bus_bwd = max(parse_bus_lanes(tags.get("lanes:bus:backward")), parse_bus_lanes(tags.get("lanes:psv:backward")))

    # Collect motor-vehicle :lanes pipe counts, cycle-lane extra slots, and bus/psv designated counts
    hints_fwd = []
    hints_bwd = []
    bike_extra_fwd = {}
    bike_extra_bwd = {}
    bus_spec_fwd = None
    bus_spec_bwd = None
    has_lane_access = False

    for k, v in tags.items():
        if ":lanes" not in k:
            continue
        pos = k.find(":lanes")
        base = k[:pos]
        suffix = k[pos + 6:]
        if suffix == ":forward":
            direction = 1
        elif suffix == ":backward":
            direction = -1
        elif suffix == "":
            direction = -1 if reverse_oneway else 1
        else:
            continue

        # turn:lanes syntax & order checks
        if base == "turn" and "turn-lanes" in enabled:
            slots = v.split("|")
            seen_right_only = False
            reported_order = False
            for slot in slots:
                tokens = [t.strip() for t in slot.split(";")] if slot else [""]
                has_left = False
                has_right = False
                has_straight = False
                for tok in tokens:
                    if tok not in KNOWN_TURN_TOKENS:
                        maybe_sep = ("through" in tok and len(tok) > 7) or ("left" in tok and "right" in tok)
                        if maybe_sep:
                            add("turn-lanes", "unknown_turn_token",
                                "Unknown %s token '%s' in edge '%s' (possible missing '|' or ';' separator)."
                                % (k, tok, wid))
                        else:
                            add("turn-lanes", "unknown_turn_token",
                                "Unknown %s token '%s' in edge '%s'." % (k, tok, wid))
                    if tok in LEFT_TURN_TOKENS:
                        has_left = True
                    if tok in RIGHT_TURN_TOKENS:
                        has_right = True
                    if tok in STRAIGHT_TURN_TOKENS:
                        has_straight = True
                if has_right and not has_left and not has_straight:
                    seen_right_only = True
                elif has_left and not has_right and not has_straight and seen_right_only and not reported_order:
                    reported_order = True
                    add("turn-lanes", "reversed_turn_lanes",
                        "Possible reversed %s order in edge '%s' (right-only lane appears left of left-only lane)."
                        % (k, wid))

        if base in ("bicycle", "cycleway") and "|" in v:
            slots = v.split("|")
            if base == "bicycle":
                desig = sum(1 for s in slots if s.strip() == "designated")
            else:
                desig = sum(1 for s in slots if s.strip() in ("lane", "exclusive", "advisory"))
            if desig > 0:
                target = bike_extra_fwd if direction > 0 else bike_extra_bwd
                target[len(slots)] = max(target.get(len(slots), 0), desig)
        if is_non_motor_lane_base(base):
            continue
        if base in ACCESS_LANE_BASES:
            has_lane_access = True
        if base not in SINGLE_TOKEN_LANE_BASES and "|" not in v:
            continue
        slots = v.split("|")
        if not slots:
            continue
        (hints_fwd if direction > 0 else hints_bwd).append((k, len(slots)))
        if base in ("bus", "psv"):
            desig = sum(1 for s in slots if s.strip() in ("designated", "lane"))
            if direction > 0:
                if base == "bus" or bus_spec_fwd is None:
                    bus_spec_fwd = desig
            else:
                if base == "bus" or bus_spec_bwd is None:
                    bus_spec_bwd = desig

    # 1. Lane balance and contraflow consistency checks
    if both_ways_lanes > 0:
        add("lanes", "lanes_both_ways",
            "Bidirectional center lane (lanes:both_ways=%d) on edge '%s' is not modeled as bidirectional (see #7906)."
            % (both_ways_lanes, wid))

    if total_lanes is not None and total_lanes > 0 and fwd_lanes and bwd_lanes:
        dir_sum = fwd_lanes + bwd_lanes + both_ways_lanes
        bus_sum = bus_fwd + bus_bwd
        if total_lanes != dir_sum:
            if bus_sum > 0 and total_lanes == dir_sum + bus_sum:
                add("lanes", "additive_bus_lanes",
                    "Lane count (%d) equals directional sum (%d) plus lanes:bus*/lanes:psv* (%d) for edge '%s'; "
                    "bus/PSV lanes should be included in lanes:forward/lanes:backward."
                    % (total_lanes, dir_sum, bus_sum, wid))
            else:
                add("lanes", "lane_sum_mismatch",
                    "Lane count (%d) does not match sum of directional lanes (%d) for edge '%s'."
                    % (total_lanes, dir_sum, wid))

    has_contra_exempt = any(
        k.startswith("oneway:") and val.strip().lower() in ("no", "false", "0")
        for k, val in tags.items()
    )
    busway_val = tags.get("busway", "").strip().lower()
    busway_left = tags.get("busway:left", "").strip().lower()
    busway_right = tags.get("busway:right", "").strip().lower()
    has_bwd_contra = (
        has_contra_exempt
        or "opposite" in busway_val
        or (busway_left not in ("", "no", "none"))
        or bus_bwd > 0
        or (bus_spec_bwd is not None and bus_spec_bwd > 0)
    )
    has_fwd_contra = (
        has_contra_exempt
        or (busway_right not in ("", "no", "none"))
        or bus_fwd > 0
        or (bus_spec_fwd is not None and bus_spec_fwd > 0)
    )
    if explicit_oneway and bwd_lanes and bwd_lanes > 0 and not has_bwd_contra:
        add("lanes", "oneway_bare_backward",
            "Edge '%s' is tagged oneway=yes with lanes:backward=%d but no contraflow exception."
            % (wid, bwd_lanes))
    if reverse_oneway and fwd_lanes and fwd_lanes > 0 and not has_fwd_contra:
        add("lanes", "oneway_bare_forward",
            "Edge '%s' is tagged oneway=%s with lanes:forward=%d but no contraflow exception."
            % (wid, tags.get("oneway", ""), fwd_lanes))

    for label, key_name, parsed_dir, parsed_bus, bus_spec, hints, bike_extra in (
        ("Forward", "lanes:forward", fwd_lanes, bus_fwd, bus_spec_fwd, hints_fwd, bike_extra_fwd),
        ("Backward", "lanes:backward", bwd_lanes, bus_bwd, bus_spec_bwd, hints_bwd, bike_extra_bwd),
    ):
        if parsed_dir and parsed_dir > 0 and parsed_bus >= parsed_dir and car_accessible:
            add("lanes", "bus_lanes_exceed_dir",
                "%s bus/PSV lane count (%d) equals or exceeds %s (%d) on car-accessible edge '%s'."
                % (label, parsed_bus, key_name, parsed_dir, wid))
        if bus_spec is not None and parsed_bus > 0 and bus_spec != parsed_bus:
            add("lanes", "bus_lanes_spec_conflict",
                "%s bus:lanes/psv:lanes designated count (%d) disagrees with lanes:bus/lanes:psv (%d) for edge '%s'."
                % (label, bus_spec, parsed_bus, wid))
        if hints:
            first_k, first_n = hints[0]
            for hk, hn in hints[1:]:
                if hn != first_n:
                    add("lane-tags", "lanes_tag_conflict",
                        "Conflicting %s :lanes counts in edge '%s': %s has %d lanes while %s has %d lanes."
                        % (label.lower(), wid, first_k, first_n, hk, hn))
            for hk, hn in hints:
                extra = bike_extra.get(hn, 0)
                if parsed_dir and parsed_dir > 0 and hn != parsed_dir and hn != parsed_dir + extra:
                    add("lane-tags", "lanes_tag_dir_mismatch",
                        "%s :lanes tag %s (%d) does not match %s (%d) for edge '%s'."
                        % (label, hk, hn, key_name, parsed_dir, wid))
                elif (label == "Forward" and explicit_oneway or label == "Backward" and reverse_oneway):
                    if (
                        not parsed_dir and total_lanes and total_lanes > 0
                        and hn != total_lanes and hn != total_lanes + extra
                    ):
                        add("lane-tags", "lanes_tag_total_mismatch",
                            "%s :lanes tag %s (%d) does not match lanes (%d) for one-way edge '%s'."
                            % (label, hk, hn, total_lanes, wid))

    if has_lane_access:
        add("lane-tags", "lane_access_hint",
            "Per-lane access tags present on edge '%s' (requires --osm.lane-access in netconvert)." % wid)

    # 2. Plausibility checks
    lanes_corroborated = False
    if total_lanes is not None and total_lanes > 0:
        if fwd_lanes and bwd_lanes and fwd_lanes + bwd_lanes + both_ways_lanes == total_lanes:
            lanes_corroborated = True
        elif is_oneway:
            own_hints = hints_bwd if reverse_oneway else hints_fwd
            if any(hn == total_lanes for _, hn in own_hints):
                lanes_corroborated = True
        elif hints_fwd and hints_bwd:
            if any(hf + hb == total_lanes for _, hf in hints_fwd for _, hb in hints_bwd):
                lanes_corroborated = True

    spd_kmh = parse_speed_kmh(tags.get("maxspeed") or tags.get("maxspeed:forward"))
    if hw == "motorway":
        if total_lanes is not None and total_lanes > 0 and (
            (not lanes_corroborated and total_lanes < opts.min_motorway_lanes)
            or total_lanes > opts.max_highway_lanes
        ):
            add("plausibility", "implausible_lanes",
                "Implausible lane count (lanes=%d) on highway.motorway edge '%s'." % (total_lanes, wid))
        if spd_kmh is not None and (spd_kmh < 20.0 or spd_kmh > opts.max_highway_speed):
            add("plausibility", "implausible_speed",
                "Implausible speed (%.2f km/h) on highway.motorway edge '%s'." % (spd_kmh, wid))
    elif hw == "residential":
        if total_lanes is not None and not lanes_corroborated and total_lanes > opts.max_residential_lanes:
            add("plausibility", "implausible_lanes",
                "Implausible lane count (lanes=%d) on highway.residential edge '%s'." % (total_lanes, wid))
        if spd_kmh is not None and spd_kmh > opts.max_residential_speed:
            add("plausibility", "implausible_speed",
                "Implausible speed (%.2f km/h) on highway.residential edge '%s'." % (spd_kmh, wid))

    if total_lanes is not None:
        if total_lanes > opts.max_highway_lanes:
            add("plausibility", "implausible_lanes",
                "Implausible lane count (lanes=%d) on edge '%s'." % (total_lanes, wid))
        elif total_lanes > 6 and not lanes_corroborated and hw not in (
            "motorway", "trunk", "primary", "motorway_link", "trunk_link", "primary_link"
        ):
            add("plausibility", "implausible_lanes",
                "Implausible lane count (lanes=%d) on highway.%s edge '%s'." % (total_lanes, hw, wid))
    if spd_kmh is not None and spd_kmh > opts.max_highway_speed:
        add("plausibility", "implausible_speed",
            "Implausible speed (%.2f km/h) on highway edge '%s'." % (spd_kmh, wid))

    width_m = parse_width_m(tags.get("width"))
    has_extra_carriageway = any(
        (k.startswith("parking:lane") or k in ("parking:left", "parking:right", "parking:both"))
        and v.strip().lower() not in ("", "no", "separate")
        for k, v in tags.items()
    ) or any(
        k in ("cycleway", "cycleway:left", "cycleway:right", "cycleway:both")
        and "lane" in v.strip().lower()
        for k, v in tags.items()
    )
    if (
        width_m is not None
        and total_lanes is not None
        and total_lanes > 0
        and car_accessible
        and hw != "service"
        and tags.get("junction", "").strip().lower() != "roundabout"
    ):
        per_lane = width_m / total_lanes
        if per_lane < opts.min_lane_width or (per_lane > opts.max_lane_width and not has_extra_carriageway):
            add("plausibility", "implausible_width",
                "Implausible per-lane width (%.2f m from width=%.2f / %d lanes) for edge '%s'."
                % (per_lane, width_m, total_lanes, wid))

    if hw == "construction" and not tags.get("construction", "").strip():
        add("plausibility", "construction_without_target",
            "Edge '%s' is tagged highway=construction without a construction=* target type." % wid)

    return is_oneway, reverse_oneway


def check_neighbors(ways, findings):
    endpoint_index = defaultdict(list)
    way_meta = []
    for idx, (wid, first_nd, last_nd, tags) in enumerate(ways):
        hw = tags.get("highway", "")
        name = tags.get("name", "").strip()
        exp_ow, rev_ow = classify_oneway(tags, hw)
        travel_start = None
        if exp_ow or rev_ow:
            travel_start = last_nd if rev_ow else first_nd
        way_meta.append((hw, name, travel_start))
        if first_nd != last_nd:
            endpoint_index[first_nd].append(idx)
            endpoint_index[last_nd].append(idx)

    for idx, (wid, first_nd, last_nd, tags) in enumerate(ways):
        hw, name, travel_start = way_meta[idx]
        is_oneway = travel_start is not None
        if not name or hw in CAR_EXCLUDED_HIGHWAYS or first_nd == last_nd:
            continue
        has_lanes = bool(tags.get("lanes") or tags.get("lanes:forward") or tags.get("lanes:backward"))
        unmarked = tags.get("lane_markings", "").strip().lower() == "no"
        has_speed = bool(tags.get("maxspeed") or tags.get("maxspeed:forward") or tags.get("maxspeed:backward"))
        if (has_lanes or unmarked) and has_speed:
            continue

        end_lanes = ([], [])
        end_speeds = ([], [])
        for slot, nd in enumerate((first_nd, last_nd)):
            for nidx in endpoint_index[nd]:
                if nidx == idx:
                    continue
                neighbor_hw, neighbor_name, neighbor_start = way_meta[nidx]
                if neighbor_hw != hw or neighbor_name != name or (neighbor_start is None) != (travel_start is None):
                    continue
                # A one-way continuation must arrive at the shared node on one way and depart on the other.
                if is_oneway and (nd == travel_start) == (nd == neighbor_start):
                    continue
                ntags = ways[nidx][3]
                nl = parse_int(ntags.get("lanes"))
                if nl is not None and nl > 0:
                    end_lanes[slot].append(nl)
                ns = ntags.get("maxspeed", "").strip()
                if ns:
                    end_speeds[slot].append(ns)

        if not has_lanes and not unmarked and end_lanes[0] and end_lanes[1]:
            all_lanes = end_lanes[0] + end_lanes[1]
            if len(set(all_lanes)) == 1 and all_lanes[0] != default_total_lanes(hw, is_oneway):
                findings.append({
                    "way_id": wid,
                    "category": "neighbors",
                    "code": "missing_lanes_neighbor",
                    "highway": hw,
                    "message": "Edge '%s' (%s) omits lanes while %d connected neighbors have lanes=%d."
                               % (wid, name, len(all_lanes), all_lanes[0]),
                })
        if not has_speed and end_speeds[0] and end_speeds[1]:
            all_speeds = end_speeds[0] + end_speeds[1]
            if len(set(all_speeds)) == 1:
                findings.append({
                    "way_id": wid,
                    "category": "neighbors",
                    "code": "missing_maxspeed_neighbor",
                    "highway": hw,
                    "message": "Edge '%s' (%s) omits maxspeed while %d connected neighbors have maxspeed=%s."
                               % (wid, name, len(all_speeds), all_speeds[0]),
                })


def main(args=None):
    opts = get_options(args)
    enabled = {c.strip() for c in opts.checks.split(",") if c.strip()}
    unknown = enabled - set(ALL_CHECKS)
    if unknown:
        sys.stderr.write("Error: Unknown check(s): %s (valid: %s)\n"
                         % (", ".join(sorted(unknown)), ", ".join(ALL_CHECKS)))
        return 2

    if isinstance(opts.osm_files, str):
        osm_files = [p.strip() for p in opts.osm_files.split(",") if p.strip()]
    else:
        osm_files = opts.osm_files
    ways = load_highway_ways(osm_files)
    findings = []
    way_dir = {}
    for wid, _, _, tags in ways:
        way_dir[wid] = check_way(wid, tags, enabled, opts, findings)

    if "neighbors" in enabled:
        check_neighbors(ways, findings)

    for f in findings:
        sys.stderr.write("Warning: %s\n" % f["message"])
    sys.stdout.write("Checked %d ways, found %d issues.\n" % (len(ways), len(findings)))

    if opts.csv_output:
        with open(opts.csv_output, "w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(
                fh, fieldnames=("way_id", "category", "code", "highway", "message"), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(findings)

    if opts.json_output:
        with open(opts.json_output, "w", encoding="utf-8") as fh:
            json.dump(findings, fh, indent=2)
            fh.write("\n")

    if opts.selection_output:
        emitted = []
        seen_sel = set()
        for f in findings:
            wid = f["way_id"]
            if wid in seen_sel:
                continue
            seen_sel.add(wid)
            is_oneway, reverse_oneway = way_dir.get(wid, (False, False))
            if reverse_oneway:
                emitted.append("edge:-%s" % wid)
            elif is_oneway:
                emitted.append("edge:%s" % wid)
            else:
                emitted.append("edge:%s" % wid)
                emitted.append("edge:-%s" % wid)
        with open(opts.selection_output, "w", encoding="utf-8", newline="\n") as fh:
            for item in emitted:
                fh.write(item + "\n")

    return 1 if (opts.fail_on_warning and findings) else 0


if __name__ == "__main__":
    sys.exit(main())
