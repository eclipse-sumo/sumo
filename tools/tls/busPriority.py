#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2024-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    busPriority.py
# @author  Sasan Amini
# @date    2024-07-17

"""
Generate an actuated tlLogic and e1Detector additional file that adds public
transport priority using custom switching rules (conditions, earlyTarget, and
next phase lists) without requiring TraCI.
"""
from __future__ import absolute_import
from __future__ import print_function

from collections import defaultdict
import os
import re
import sys

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(THIS_DIR))

import sumolib  # noqa
from sumolib.miscutils import intIfPossible  # noqa
from sumolib.net import TLSProgram  # noqa
from sumolib.sensors.inductive_loop import InductiveLoop  # noqa


class PriorityRequest:
    """Description of one priority request (an approach or movement group)."""

    def __init__(self, suffix, in_edge, target_links, out_edges, out_lanes):
        self.suffix = suffix
        self.in_edge = in_edge
        self.target_links = tuple(sorted(set(target_links)))
        self.out_edges = list(out_edges)
        self.out_lanes = list(out_lanes)
        self.signin_cond_id = ""
        self.signin_cond_value = ""
        self.signout_cond_id = ""
        self.signout_cond_value = ""


def get_options(args=None):
    ap = sumolib.options.ArgumentParser(
        description="Generate actuated tlLogic and induction loop definitions for bus priority without TraCI.")
    ap.add_argument("-n", "--net-file", category="input", dest="net", required=True,
                    type=ap.net_file, help="Input SUMO network file (mandatory)")
    ap.add_argument("-a", "--additional-files", category="input", dest="additional", default=None,
                    type=ap.additional_file,
                    help="Optional comma-separated additional/tll files containing tlLogic definitions")
    ap.add_argument("-o", "--output-file", category="output", dest="out", required=True,
                    type=ap.additional_file,
                    help="Output additional file with generated detectors and tlLogic definitions (mandatory)")
    ap.add_argument("--tls-ids", dest="tls_ids", default=None,
                    help="Comma-separated list of traffic light IDs to process (default: all available)")
    ap.add_argument("--program-id", dest="program_id", default=None,
                    help="Input tlLogic programID to modify (default: latest available program)")
    ap.add_argument("--output-program-id", dest="output_program_id", default=None,
                    help="ProgramID for the generated tlLogic (default: '<program-id>_bus_priority')")
    ap.add_argument("--vtypes", dest="vtypes", default="bus tram",
                    help="Space- or comma-separated vehicle type IDs detected by priority loops (default: 'bus tram')")
    ap.add_argument("--vclasses", dest="vclasses", default="bus tram",
                    help="Space- or comma-separated vehicle classes used to select eligible lanes "
                         "(default: 'bus tram')")
    ap.add_argument("-d", "--signin-distance", dest="signin_distance", type=float, default=100.0,
                    help="Upstream distance from the stop line for sign-in detectors in meters (default: 100)")
    ap.add_argument("--signout-distance", dest="signout_distance", type=float, default=5.0,
                    help="Downstream distance past the intersection for sign-out detectors in meters (default: 5)")
    ap.add_argument("--signin-time", dest="signin_time", type=float, default=8.0,
                    help="Detection time window in seconds for sign-in conditions (default: 8)")
    ap.add_argument("--signout-time", dest="signout_time", type=float, default=6.0,
                    help="Detection time window in seconds for sign-out conditions (default: 6)")
    ap.add_argument("-y", "--yellow-time", dest="yellow_time", type=int, default=3,
                    help="Duration of yellow transition phases in seconds (default: 3)")
    ap.add_argument("-r", "--red-time", dest="red_time", type=int, default=2,
                    help="Duration of all-red clearance phases in seconds (default: 2)")
    ap.add_argument("--min-dur", dest="min_dur", type=int, default=5,
                    help="Minimum green duration in seconds for priority and static base stages (default: 5)")
    ap.add_argument("--max-dur", dest="max_dur", type=int, default=60,
                    help="Maximum green duration in seconds for priority green phases (default: 60)")
    ap.add_argument("--reuse-phases", dest="reuse_phases", action="store_true", default=False,
                    help="Reuse an existing green stage serving all requested links instead of building a "
                         "dedicated approach-only phase")
    ap.add_argument("--use-next-edges", dest="use_next_edges", action="store_true", default=False,
                    help="Group priority requests by turning movement and filter sign-in detectors via nextEdges")
    ap.add_argument("--detector-output", dest="detector_output", default="NUL",
                    help="Output file attribute for generated e1Detector elements (default: 'NUL')")
    ap.add_argument("--detector-freq", dest="detector_freq", type=float, default=60.0,
                    help="Aggregation frequency attribute for generated e1Detector elements in seconds (default: 60)")
    ap.add_argument("--meso-tls", dest="meso_tls", action="store_true", default=False,
                    help="Set mesoTLS='true' on generated detectors for mesoscopic simulation")
    ap.add_argument("--show-detectors", dest="show_detectors", action="store_true", default=False,
                    help="Set tlLogic parameter show-detectors='true'")
    options = ap.parse_args(args=args)
    if options.yellow_time < 1:
        ap.error("--yellow-time must be at least 1")
    if options.red_time < 0:
        ap.error("--red-time must be non-negative")
    if options.min_dur < 1:
        ap.error("--min-dur must be at least 1")
    if options.max_dur < options.min_dur:
        ap.error("--max-dur must be greater than or equal to --min-dur")
    if options.signin_distance < 0 or options.signout_distance < 0:
        ap.error("--signin-distance and --signout-distance must be non-negative")
    if options.signin_time <= 0 or options.signout_time <= 0:
        ap.error("--signin-time and --signout-time must be positive")
    return options


def parse_tokens(text):
    if not text:
        return []
    return [tok for tok in text.replace(",", " ").split() if tok]


def sanitize_id(raw_id, used_ids):
    base = re.sub(r"[^A-Za-z0-9_]", "_", raw_id)
    if not base or not base[0].isalpha():
        base = "c_" + base
    candidate = base
    suffix = 2
    while candidate in used_ids:
        candidate = "%s_%d" % (base, suffix)
        suffix += 1
    used_ids.add(candidate)
    return candidate


def lane_allows_any(lane, vclasses):
    if not vclasses:
        return True
    return any(lane.allows(vc) for vc in vclasses)


def is_green_stage(phase):
    state = phase.state
    return ("G" in state or "g" in state) and "y" not in state and "Y" not in state and "u" not in state


def yellow_state(state):
    result = []
    for ch in state:
        if ch in ("G", "g"):
            result.append("y")
        elif ch in ("y", "Y", "u"):
            result.append("r")
        else:
            result.append(ch)
    return "".join(result)


def build_transition_states(init_state, dest_state):
    """Build intermediate yellow and clearance states between init_state and dest_state.

    Returns (None, None) when no link needs a yellow clearance transition.
    """
    trans_y = []
    for old, new in zip(init_state, dest_state):
        if old == "G" and new == "G":
            trans_y.append("G")
        elif old == "g" and new in ("G", "g"):
            trans_y.append("g")
        elif old in ("G", "g"):
            trans_y.append("y")
        elif old in ("y", "Y", "u"):
            trans_y.append("r")
        else:
            trans_y.append(old)
    trans_y_str = "".join(trans_y)
    if "y" not in trans_y_str:
        return None, None
    trans_r_str = trans_y_str.replace("y", "r")
    return trans_y_str, trans_r_str


def find_best_existing_state(green_stages, target_links):
    best_state = None
    max_g_count = -1
    for _, phase in green_stages:
        state = phase.state
        if all(idx < len(state) and state[idx] == "G" for idx in target_links):
            g_count = state.count("G")
            if g_count > max_g_count:
                max_g_count = g_count
                best_state = state
    return best_state


def build_dedicated_state(state_len, target_links):
    chars = ["r"] * state_len
    for idx in target_links:
        if 0 <= idx < state_len:
            chars[idx] = "G"
    return "".join(chars)


def get_signin_edge(edge, signin_distance, vclasses):
    """Find the upstream edge, lane position, and downstream path to place sign-in detectors."""
    cur_edge = edge
    length_sum = cur_edge.getLength()
    visited = set([cur_edge.getID()])
    path_after_det = []

    while length_sum < signin_distance:
        up_node = cur_edge.getFromNode()
        if up_node.getType().startswith("traffic_light"):
            return cur_edge, round(min(5.0, cur_edge.getLength() / 2.0), 2), path_after_det

        incoming_map = cur_edge.getIncoming()
        straight_cands = []
        other_cands = []
        for cand_edge in sorted(incoming_map.keys(), key=lambda e: e.getID()):
            if cand_edge.getID() in visited:
                continue
            if not any(lane_allows_any(lane, vclasses) for lane in cand_edge.getLanes()):
                continue
            conns = incoming_map[cand_edge]
            dirs = set(c.getDirection() for c in conns)
            if dirs == set(["t"]):
                continue
            if "s" in dirs:
                straight_cands.append(cand_edge)
            else:
                other_cands.append(cand_edge)

        next_edge = None
        if straight_cands:
            next_edge = straight_cands[0]
        elif len(other_cands) == 1:
            next_edge = other_cands[0]

        if next_edge is None:
            print("Warning: Sign-in distance %s exceeds available upstream length for edge '%s'; "
                  "placing detector on edge '%s'." % (
                      intIfPossible(signin_distance), edge.getID(), cur_edge.getID()),
                  file=sys.stderr)
            return cur_edge, round(min(5.0, cur_edge.getLength() / 2.0), 2), path_after_det

        path_after_det = [cur_edge] + path_after_det
        cur_edge = next_edge
        visited.add(cur_edge.getID())
        length_sum += cur_edge.getLength()

    pos = round(max(0.0, length_sum - signin_distance), 2)
    return cur_edge, pos, path_after_det


def load_additional_programs(net, additional_files):
    """Load tlLogic elements from additional/tll files onto the sumolib network."""
    loaded_tls_ids = []
    latest_program = {}
    for filename in parse_tokens(additional_files):
        for logic in sumolib.xml.parse(filename, "tlLogic"):
            tl_id = logic.id
            if tl_id not in net._id2tls:
                print("Warning: Traffic light '%s' from '%s' not found in network; skipping." % (
                    tl_id, filename), file=sys.stderr)
                continue
            offset = intIfPossible(float(logic.offset)) if logic.offset is not None else 0
            tl_type = logic.type if logic.type else "actuated"
            program = TLSProgram(logic.programID, offset, tl_type)
            if logic.phase:
                for p in logic.phase:
                    min_dur = intIfPossible(float(p.minDur)) if p.minDur is not None else -1
                    max_dur = intIfPossible(float(p.maxDur)) if p.maxDur is not None else -1
                    next_list = [int(x) for x in p.next.split()] if p.next else []
                    name = p.attr_name if p.attr_name is not None else ""
                    early_target = p.earlyTarget if p.earlyTarget is not None else ""
                    program.addPhase(
                        p.state,
                        intIfPossible(float(p.duration)),
                        min_dur,
                        max_dur,
                        next_list,
                        name,
                        early_target
                    )
            if logic.param:
                for param in logic.param:
                    program.setParam(param.key, param.value)
            if logic.condition:
                for cond in logic.condition:
                    program.addCondition(cond.id, cond.value)
            net.getTLS(tl_id).addProgram(program)
            if tl_id not in loaded_tls_ids:
                loaded_tls_ids.append(tl_id)
            latest_program[tl_id] = logic.programID
    return loaded_tls_ids, latest_program


def collect_priority_requests(tls, vclasses, use_next_edges):
    """Collect deterministic priority requests for a traffic light."""
    by_in_edge = defaultdict(list)
    links = tls.getLinks()
    for link_idx in sorted(links.keys()):
        for in_lane, out_lane, idx in links[link_idx]:
            if not lane_allows_any(in_lane, vclasses):
                continue
            by_in_edge[in_lane.getEdge()].append((idx, in_lane, out_lane))

    requests = []
    for in_edge in sorted(by_in_edge.keys(), key=lambda e: e.getID()):
        entries = by_in_edge[in_edge]
        if not use_next_edges:
            target_links = sorted(set(idx for idx, _, _ in entries))
            out_lanes_by_id = {}
            out_edges_by_id = {}
            for _, _, out_lane in entries:
                if lane_allows_any(out_lane, vclasses):
                    out_lanes_by_id[out_lane.getID()] = out_lane
                    out_edges_by_id[out_lane.getEdge().getID()] = out_lane.getEdge()
            if not out_lanes_by_id:
                continue
            out_edges = [out_edges_by_id[eid] for eid in sorted(out_edges_by_id.keys())]
            out_lanes = [out_lanes_by_id[lid] for lid in sorted(out_lanes_by_id.keys())]
            requests.append(PriorityRequest(in_edge.getID(), in_edge, target_links, out_edges, out_lanes))
        else:
            by_out_edge = defaultdict(lambda: (set(), {}))
            for idx, _, out_lane in entries:
                if not lane_allows_any(out_lane, vclasses):
                    continue
                out_edge = out_lane.getEdge()
                link_set, lane_map = by_out_edge[out_edge]
                link_set.add(idx)
                lane_map[out_lane.getID()] = out_lane

            grouped_by_links = defaultdict(lambda: ([], {}))
            for out_edge in sorted(by_out_edge.keys(), key=lambda e: e.getID()):
                link_set, lane_map = by_out_edge[out_edge]
                link_key = tuple(sorted(link_set))
                edge_list, all_lanes = grouped_by_links[link_key]
                edge_list.append(out_edge)
                all_lanes.update(lane_map)

            for link_key in sorted(grouped_by_links.keys()):
                out_edges, lane_map = grouped_by_links[link_key]
                out_lanes = [lane_map[lid] for lid in sorted(lane_map.keys())]
                suffix = "%s_%s" % (in_edge.getID(), "_".join(e.getID() for e in out_edges))
                requests.append(PriorityRequest(suffix, in_edge, link_key, out_edges, out_lanes))
    return requests


def build_bus_priority(net, tls_id, options, preferred_program_id=None):
    """Build sign-in/sign-out detectors and an actuated priority TLSProgram for tls_id."""
    if tls_id not in net._id2tls:
        print("Warning: Traffic light '%s' not found in network; skipping." % tls_id, file=sys.stderr)
        return None
    tls = net.getTLS(tls_id)
    programs = tls.getPrograms()
    if not programs:
        print("Warning: Traffic light '%s' has no programs; skipping." % tls_id, file=sys.stderr)
        return None

    if options.program_id is not None:
        if options.program_id not in programs:
            print("Warning: Program '%s' not found for traffic light '%s'; skipping." % (
                options.program_id, tls_id), file=sys.stderr)
            return None
        prog_id = options.program_id
    elif preferred_program_id is not None and preferred_program_id in programs:
        prog_id = preferred_program_id
    else:
        prog_id = list(programs.keys())[-1]

    base_prog = programs[prog_id]
    orig_phases = base_prog.getPhases()
    if not orig_phases:
        print("Warning: Program '%s' of traffic light '%s' has no phases; skipping." % (
            prog_id, tls_id), file=sys.stderr)
        return None

    state_len = len(orig_phases[0].state)
    stage_indices = [idx for idx, phase in enumerate(orig_phases) if is_green_stage(phase)]
    if not stage_indices:
        print("Warning: Program '%s' of traffic light '%s' has no green stages; skipping." % (
            prog_id, tls_id), file=sys.stderr)
        return None

    vclasses = parse_tokens(options.vclasses)
    vtypes_str = " ".join(parse_tokens(options.vtypes))
    requests = collect_priority_requests(tls, vclasses, options.use_next_edges)
    if not requests:
        print("Warning: Traffic light '%s' has no approaches allowing vClasses '%s'; skipping." % (
            tls_id, " ".join(vclasses)), file=sys.stderr)
        return None

    if options.signout_time <= options.min_dur:
        print("Warning: --signout-time (%s) is not greater than --min-dur (%s); early sign-out "
              "events during minDur may be missed." % (
                  intIfPossible(options.signout_time), options.min_dur), file=sys.stderr)

    signin_time_val = intIfPossible(options.signin_time)
    signout_time_val = intIfPossible(options.signout_time)
    det_freq = intIfPossible(options.detector_freq)

    used_det_ids = set()
    used_cond_ids = set()
    signin_detectors = []
    signout_detectors = []
    signout_det_by_lane = {}

    for req in requests:
        det_edge, det_pos, upstream_path = get_signin_edge(req.in_edge, options.signin_distance, vclasses)
        eligible_lanes = [lane for lane in det_edge.getLanes() if lane_allows_any(lane, vclasses)]
        req_signin_dets = []
        upstream_ids = [e.getID() for e in upstream_path]

        if options.use_next_edges:
            for out_edge in req.out_edges:
                next_edges_str = " ".join(upstream_ids + [out_edge.getID()])
                for lane in eligible_lanes:
                    det_id = sanitize_id("signin_%s_%s_%s_%d" % (
                        tls_id, req.in_edge.getID(), out_edge.getID(), lane.getIndex()), used_det_ids)
                    det = InductiveLoop(
                        id=det_id,
                        lane=lane.getID(),
                        pos=intIfPossible(det_pos),
                        frequency=det_freq,
                        file=options.detector_output,
                        friendlyPos="true",
                        vTypes=vtypes_str,
                        nextEdges=next_edges_str,
                        mesoTLS=options.meso_tls
                    )
                    signin_detectors.append(det)
                    req_signin_dets.append(det)
        else:
            need_upstream_filter = bool(upstream_ids) and len(det_edge.getOutgoing()) > 1
            next_edges_str = " ".join(upstream_ids) if need_upstream_filter else ""
            for lane in eligible_lanes:
                det_id = sanitize_id("signin_%s_%s_%s_%d" % (
                    tls_id, req.in_edge.getID(), det_edge.getID(), lane.getIndex()), used_det_ids)
                det = InductiveLoop(
                    id=det_id,
                    lane=lane.getID(),
                    pos=intIfPossible(det_pos),
                    frequency=det_freq,
                    file=options.detector_output,
                    friendlyPos="true",
                    vTypes=vtypes_str,
                    nextEdges=next_edges_str,
                    mesoTLS=options.meso_tls
                )
                signin_detectors.append(det)
                req_signin_dets.append(det)

        req.signin_cond_id = sanitize_id("signin_%s_%s" % (tls_id, req.suffix), used_cond_ids)
        req.signin_cond_value = " or ".join("%s > z:%s" % (signin_time_val, d.id) for d in req_signin_dets)

        req_signout_dets = []
        for out_lane in req.out_lanes:
            lid = out_lane.getID()
            if lid not in signout_det_by_lane:
                out_pos = (options.signout_distance if out_lane.getLength() >= options.signout_distance
                           else round(out_lane.getLength() / 2.0, 2))
                det_id = sanitize_id("signout_%s_%s" % (tls_id, lid), used_det_ids)
                det = InductiveLoop(
                    id=det_id,
                    lane=lid,
                    pos=intIfPossible(out_pos),
                    frequency=det_freq,
                    file=options.detector_output,
                    friendlyPos="true",
                    vTypes=vtypes_str,
                    mesoTLS=options.meso_tls
                )
                signout_det_by_lane[lid] = det
                signout_detectors.append(det)
            req_signout_dets.append(signout_det_by_lane[lid])

        req.signout_cond_id = sanitize_id("signout_%s_%s" % (tls_id, req.suffix), used_cond_ids)
        req.signout_cond_value = " or ".join("%s > z:%s" % (signout_time_val, d.id) for d in req_signout_dets)

    out_prog_id = options.output_program_id if options.output_program_id else "%s_bus_priority" % prog_id
    out_prog = TLSProgram(id=out_prog_id, offset=base_prog.getOffset(), type="actuated")
    for k, v in base_prog.getParams().items():
        out_prog.setParam(k, v)
    if options.show_detectors:
        out_prog.setParam("show-detectors", "true")
    for cid, cval in getattr(base_prog, "_conditions", {}).items():
        out_prog.addCondition(cid, cval)

    num_orig = len(orig_phases)
    stage_set = set(stage_indices)
    for idx, phase in enumerate(orig_phases):
        min_dur = phase.minDur
        max_dur = phase.maxDur
        if idx in stage_set:
            if min_dur < 0:
                min_dur = min(options.min_dur, phase.duration)
            if max_dur < 0:
                max_dur = max(min_dur, phase.duration)
        if phase.next:
            next_list = list(phase.next)
        elif idx == num_orig - 1:
            next_list = [0]
        else:
            next_list = []
        out_prog.addPhase(
            state=phase.state,
            duration=phase.duration,
            minDur=min_dur,
            maxDur=max_dur,
            next=next_list,
            name=phase.name,
            earlyTarget=phase.earlyTarget
        )

    out_phases = out_prog.getPhases()
    normal_next_by_stage = {}
    for stage_idx in stage_indices:
        stage_phase = out_phases[stage_idx]
        normal_next = list(stage_phase.next) if stage_phase.next else [(stage_idx + 1) % num_orig]
        normal_next_by_stage[stage_idx] = normal_next
        for succ in normal_next:
            if not out_phases[succ].earlyTarget:
                out_phases[succ].earlyTarget = "DEFAULT"

    green_stages = [(idx, out_phases[idx]) for idx in stage_indices]
    ext_min_dur = min(2, options.min_dur)

    for pos_in_stages, stage_idx in enumerate(stage_indices):
        stage_phase = out_phases[stage_idx]
        return_targets = stage_indices[pos_in_stages + 1:] + stage_indices[:pos_in_stages + 1]
        if any(out_phases[t].earlyTarget for t in return_targets):
            return_targets = [return_targets[0]]

        prio_entries = []
        for req in requests:
            if all(idx < state_len and stage_phase.state[idx] == "G" for idx in req.target_links):
                dest_state = stage_phase.state
            else:
                dest_state = None
                if options.reuse_phases:
                    dest_state = find_best_existing_state(green_stages, req.target_links)
                if dest_state is None:
                    dest_state = build_dedicated_state(state_len, req.target_links)

            trans_y, trans_r = build_transition_states(stage_phase.state, dest_state)
            entry_idx = len(out_phases)
            prio_entries.append(entry_idx)
            out_y_state = yellow_state(dest_state)
            out_r_state = "r" * state_len

            already_green = all(idx < state_len and stage_phase.state[idx] in ("G", "g")
                                for idx in req.target_links)
            p_min = ext_min_dur if already_green else options.min_dur
            p_dur = max(p_min, min(10, options.max_dur))

            if trans_y is None:
                out_y_idx = entry_idx + 1
                out_prog.addPhase(
                    state=dest_state,
                    duration=p_dur,
                    minDur=p_min,
                    maxDur=options.max_dur,
                    next=[out_y_idx],
                    earlyTarget=req.signin_cond_id
                )
                if options.red_time > 0:
                    out_prog.addPhase(
                        state=out_y_state,
                        duration=options.yellow_time,
                        next=(),
                        earlyTarget=req.signout_cond_id
                    )
                    out_prog.addPhase(
                        state=out_r_state,
                        duration=options.red_time,
                        next=return_targets
                    )
                else:
                    out_prog.addPhase(
                        state=out_y_state,
                        duration=options.yellow_time,
                        next=return_targets,
                        earlyTarget=req.signout_cond_id
                    )
            else:
                out_prog.addPhase(
                    state=trans_y,
                    duration=options.yellow_time,
                    next=(),
                    earlyTarget=req.signin_cond_id
                )
                if options.red_time > 0:
                    out_prog.addPhase(
                        state=trans_r,
                        duration=options.red_time,
                        next=()
                    )
                out_y_idx = len(out_phases) + 1
                out_prog.addPhase(
                    state=dest_state,
                    duration=p_dur,
                    minDur=p_min,
                    maxDur=options.max_dur,
                    next=[out_y_idx]
                )
                if options.red_time > 0:
                    out_prog.addPhase(
                        state=out_y_state,
                        duration=options.yellow_time,
                        next=(),
                        earlyTarget=req.signout_cond_id
                    )
                    out_prog.addPhase(
                        state=out_r_state,
                        duration=options.red_time,
                        next=return_targets
                    )
                else:
                    out_prog.addPhase(
                        state=out_y_state,
                        duration=options.yellow_time,
                        next=return_targets,
                        earlyTarget=req.signout_cond_id
                    )

            out_prog.addCondition(req.signin_cond_id, req.signin_cond_value)
            out_prog.addCondition(req.signout_cond_id, req.signout_cond_value)

        stage_phase.next = prio_entries + normal_next_by_stage[stage_idx]

    return signin_detectors + signout_detectors, out_prog


def main(options):
    net = sumolib.net.readNet(options.net, withConnections=True, withPrograms=True)
    additional_tls_ids = []
    preferred_programs = {}
    if options.additional:
        additional_tls_ids, preferred_programs = load_additional_programs(net, options.additional)

    if options.tls_ids:
        tls_ids = parse_tokens(options.tls_ids)
    elif additional_tls_ids:
        tls_ids = additional_tls_ids
    else:
        tls_ids = sorted(tls.getID() for tls in net.getTrafficLights())

    results = []
    for tls_id in tls_ids:
        built = build_bus_priority(net, tls_id, options, preferred_programs.get(tls_id))
        if built is not None:
            results.append((tls_id, built[0], built[1]))

    with open(options.out, "w") as outf:
        sumolib.xml.writeHeader(outf, os.path.basename(__file__), "additional", options=options)
        for _, detectors, _ in results:
            for det in detectors:
                outf.write("  %s\n" % det.toXML())
        for tls_id, _, prog in results:
            outf.write(prog.toXML(tls_id))
        outf.write("</additional>\n")


if __name__ == "__main__":
    main(get_options())
