#!/usr/bin/env python3
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    fleet.py
# @author  Justin Stewart
# @date    2026-11-20

"""
Fleet tool: the MOVES-proportioned vehicle mix for an urban arterial (MOVES road type 5), written as SUMO
vehicle types, and optionally assigned to the vehicles of a route file.

The mix has two levels. Source types (passenger car, transit bus, ...) get their share of the vehicle-miles
driven on the road type, reproducing how MOVES's TotalActivityGenerator splits HPMS miles across source types
(vehicle population x age distribution x relative mileage accumulation, then the road type distribution).
Inside a source type, the classes (regClass, fuel, engine technology, model year) follow the age distribution,
the relative mileage by age and the model-year fuel/technology shares of sampleVehiclePopulation.

    fleet.py --dump movesdb20260729.zip --year 2024 --templates my_vtypes.xml --vtypes moves_vtypes.xml \\
        --classes-out fleet.txt
    fleet.py --dump movesdb20260729.zip --year 2024 --assign-routes in.rou.xml out.rou.xml --seed 42

--keep-variants keeps the per-vehicle variants of the template types. A route file often derives variant types from
a base type (passenger_L from passenger, with its own startupDelay, say, or passenger_J with another impatience) and
gives some vehicles the variant; --assign-routes would otherwise give those vehicles the plain MOVES type and lose the
variant's behavior. With the option, a vehicle whose type id is a template's id plus a suffix gets the type
moves_<class><suffix>: the MOVES class's own vType (template attributes, vClass, emissionClass) plus whatever the
variant has that differs from its base template (attributes with another value or missing from the base, and child
elements the base lacks), except the identity of the vehicle (id, probability, vClass, emissionClass, length, width,
height, guiShape, imgFile, mass), which stays the MOVES class's. The templates are the vTypes named like a SUMO
vClass of the fleet (passenger, bus, truck, ...), read from the route file and --templates (which wins). Only the
variants actually used are written, as vTypes into the output route file before the first vehicle. If two
variants with the same suffix differ from their bases in different ways, the id also names the template:
moves_<class><suffix>_<template>. The class a vehicle gets does not depend on this option.

--starts inner --net NET marks the vehicles that depart from an inner edge as starts, for the start exhaust of the
MOVES emission model: each such vehicle gets <param key="moves.start" value="true"/> (a vehicle's own param overrides
its vType's). The first edge of a vehicle is that of its route (embedded or referenced by id) or the from edge of a
trip; it is inner if sumolib's Edge.is_fringe() is false, so a vehicle entering the network at its border is not
marked. Edge.is_fringe() is true for an edge without incoming or without outgoing connections, so a first edge
that is a dead end inside the network also counts as fringe (not marked). Routes that cannot be resolved (route
distributions, edges missing from the net) and vehicles with a departEdge attribute (which departs from another
edge of the route) are refused. The rule judges the network, not the demand: a study area whose demand inserts
its through traffic on approach edges behind the border (not on the border edges) gets those vehicles marked too,
so count the marked vehicles in the output before using it. The default, --starts none, marks nothing.

By default the source type shares are those of the whole year; --month and --day-type use MOVES's month, day
and hour VMT fractions to give those of one month and day type. Only a base year of the database can be used
(the default database marks 1990 and 1999-2034). A county database (--county-db) may replace sourceTypeYearVMT,
roadTypeDistribution, sourceTypeYear, sourceTypeAgeDistribution and the other tables read here; tables it leaves
empty come from --dump.
"""
import argparse
import bisect
import copy
import hashlib
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from xml.sax.saxutils import escape, unescape

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from emissions.moves import movesdb  # noqa: E402
from emissions.moves.importer import DAY_TYPES  # noqa: E402
from emissions.moves.scenario import ClassKey  # noqa: E402

# SUMO vehicle class of each MOVES source type, the closest vClass for lane permissions and routing
VCLASS = {11: "motorcycle", 21: "passenger", 31: "passenger", 32: "delivery", 41: "bus", 42: "bus", 43: "coach",
          51: "truck", 52: "truck", 53: "truck", 54: "truck", 61: "trailer", 62: "trailer"}
MAX_AGE = 40                 # MOVES ages 0-40; age 40 stands for 40 and older
FUEL_CELL_ENGTECH = 40       # classes the rate import does not validate
ASSIGNED = ("vehicle", "trip")
# attributes of a variant that are never carried onto a MOVES type: they say what kind of vehicle it is, which the
# MOVES class and its template decide
VARIANT_IDENTITY = ("id", "probability", "vClass", "emissionClass", "length", "width", "height", "guiShape", "imgFile",
                    "mass")


class FleetError(ValueError):
    pass


def _table(db, county_db, name):
    """Rows of a table (keys lower-cased): the county database's if it has any, else the default database's."""
    for source in (county_db, db):
        if source is None:
            continue
        cache = source.__dict__.setdefault("_fleet_rows", {})
        if name not in cache:
            try:
                cache[name] = [{k.lower(): v for k, v in r.items()} for r in source.rows(name)]
            except KeyError:
                cache[name] = []
        if cache[name]:
            return cache[name]
    return []


def _check_base_year(db, county_db, year):
    ok = {r["yearid"] for r in _table(db, county_db, "year") if str(r.get("isbaseyear")).upper() == "Y"}
    if year not in ok:
        raise FleetError("year %d is not a base year in the database; population growth from an earlier base year "
                         "is not implemented" % year)


def _source_type_vmt(db, year, county_db):
    """Annual vehicle-miles by source type, summed over ages (before the road type split)."""
    _check_base_year(db, county_db, year)
    pop = defaultdict(dict)                       # sourceType -> age -> population
    totals = {r["sourcetypeid"]: r["sourcetypepopulation"] for r in _table(db, county_db, "sourcetypeyear")
              if r["yearid"] == year}
    for r in _table(db, county_db, "sourcetypeagedistribution"):
        if r["yearid"] == year and r["sourcetypeid"] in totals and r["agefraction"] is not None:
            pop[r["sourcetypeid"]][r["ageid"]] = totals[r["sourcetypeid"]] * r["agefraction"]
    mar = {(r["sourcetypeid"], r["ageid"]): r["relativemar"] for r in _table(db, county_db, "sourcetypeage")
           if r["relativemar"] is not None}
    weight = {st: {a: p * mar[(st, a)] for a, p in ages.items() if (st, a) in mar} for st, ages in pop.items()}

    county_vmt = {r["sourcetypeid"]: r["vmt"] for r in _table(None, county_db, "sourcetypeyearvmt")
                  if r["yearid"] == year}
    if county_vmt:
        # VMT given by source type: only the split by age remains, so each type keeps exactly its reported miles
        return {st: v for st, v in county_vmt.items() if sum(weight.get(st, {}).values()) > 0}

    hpms = {r["sourcetypeid"]: r["hpmsvtypeid"] for r in _table(db, county_db, "sourceusetype")}
    base_vmt = {r["hpmsvtypeid"]: r["hpmsbaseyearvmt"] for r in _table(db, county_db, "hpmsvtypeyear")
                if r["yearid"] == year}
    hpms_pop, hpms_travel = defaultdict(float), defaultdict(float)
    for st, ages in pop.items():
        hpms_pop[hpms.get(st)] += sum(ages.values())
    for st, ages in weight.items():
        for a, w in ages.items():
            if hpms_pop[hpms.get(st)] > 0:
                hpms_travel[hpms.get(st)] += w / hpms_pop[hpms.get(st)]
    out = {}
    for st, ages in weight.items():
        h = hpms.get(st)
        if h in base_vmt and hpms_travel[h] > 0:
            # TravelFraction = (population share within the HPMS type x relativeMAR) / HPMSTravelFraction
            out[st] = base_vmt[h] * sum(ages.values()) / hpms_pop[h] / hpms_travel[h]
    return out


def _temporal(db, county_db, road_type, month, day):
    """Per source type, the fraction of its annual miles driven in that month and day type on that road type:
    monthVMTFraction x dayVMTFraction x the sum of hourVMTFraction over the hours."""
    mon = {r["sourcetypeid"]: r["monthvmtfraction"] for r in _table(db, county_db, "monthvmtfraction")
           if r["monthid"] == month}
    dayf = {r["sourcetypeid"]: r["dayvmtfraction"] for r in _table(db, county_db, "dayvmtfraction")
            if r["monthid"] == month and r["roadtypeid"] == road_type and r["dayid"] == day}
    hours = defaultdict(float)
    for r in _table(db, county_db, "hourvmtfraction"):
        if r["roadtypeid"] == road_type and r["dayid"] == day:
            hours[r["sourcetypeid"]] += r["hourvmtfraction"]
    return {st: mon[st] * dayf[st] * hours[st] for st in mon if st in dayf}


def source_type_shares(db, year, road_type=5, county_db=None, month=None, day=None):
    """Share of the vehicle-miles on one road type by MOVES source type; shares sum to 1, zero shares are omitted.

    The shares are those of the whole year. With month (1-12) and day (MOVES dayID, 5 weekday, 2 weekend) they are
    those of that month and day type instead, which differ by source type (MOVES's *VMTFraction tables)."""
    if (month is None) != (day is None):
        raise FleetError("month and day must be given together")
    rtd = {r["sourcetypeid"]: r["roadtypevmtfraction"] for r in _table(db, county_db, "roadtypedistribution")
           if r["roadtypeid"] == road_type and r["roadtypevmtfraction"] is not None}
    when = _temporal(db, county_db, road_type, month, day) if month is not None else None
    vmt = {st: v * rtd[st] * (1.0 if when is None else when.get(st, 0.0))
           for st, v in _source_type_vmt(db, year, county_db).items() if rtd.get(st, 0) > 0}
    vmt = {st: v for st, v in vmt.items() if v > 0}
    total = sum(vmt.values())
    if total <= 0:
        raise FleetError("no vehicle-miles on road type %d in %d" % (road_type, year))
    return {st: v / total for st, v in sorted(vmt.items())}


def class_weights(db, year, sourceType, exclude_engtech=(), county_db=None):
    """Shares of the classes of one source type, summing to 1: age fraction x relativeMAR(age) x stmyFraction.

    Model years run from year-40 to year. Classes of weight 0 are left out, and so are classes whose engine
    technology is in exclude_engtech (the rest is renormalized)."""
    frac = {r["ageid"]: r["agefraction"] for r in _table(db, county_db, "sourcetypeagedistribution")
            if r["sourcetypeid"] == sourceType and r["yearid"] == year and r["agefraction"] is not None}
    mar = {r["ageid"]: r["relativemar"] for r in _table(db, county_db, "sourcetypeage")
           if r["sourcetypeid"] == sourceType and r["relativemar"] is not None}
    by_year = defaultdict(list)
    for r in _table(db, county_db, "samplevehiclepopulation"):
        if r["sourcetypeid"] == sourceType:
            by_year[r["modelyearid"]].append(r)
    weights = {}
    for age in range(MAX_AGE + 1):
        base = frac.get(age, 0.0) * mar.get(age, 0.0)
        if base <= 0:
            continue
        rows = by_year.get(year - age)
        if not rows:
            raise FleetError("source type %d has vehicles of age %d (model year %d) but no sampleVehiclePopulation "
                             "rows for that model year" % (sourceType, age, year - age))
        for r in rows:
            w = base * r["stmyfraction"]
            if w > 0 and r["engtechid"] not in exclude_engtech:
                weights[ClassKey(sourceType, r["regclassid"], r["fueltypeid"], r["engtechid"], year - age)] = w
    total = sum(weights.values())
    if total > 0:
        return {k: w / total for k, w in weights.items()}
    if any(frac.get(a, 0) * mar.get(a, 0) > 0 for a in range(MAX_AGE + 1)):
        return {}            # every class of the type was excluded
    raise FleetError("source type %d has no vehicles in %d" % (sourceType, year))


def fleet_mix(db, year, road_type=5, exclude_engtech=(), county_db=None, month=None, day=None):
    """Share of each class among the vehicles on the road type (source type share x class weight)."""
    mix = {}
    for st, share in source_type_shares(db, year, road_type, county_db, month, day).items():
        for k, w in class_weights(db, year, st, exclude_engtech, county_db).items():
            mix[k] = share * w
    total = sum(mix.values())      # 1, unless a whole source type was excluded
    return {k: v / total for k, v in sorted(mix.items(), key=lambda kv: kv[0].name())}


def read_templates(path):
    """{vType id: vType element} from a file that holds vType elements anywhere in it (children are kept)."""
    out = {}
    for t in ET.parse(path).getroot().iter("vType"):
        if t.get("id"):
            out[t.get("id")] = t
    return out


def class_vtype(k, template):
    """The vType element of a class: the template's attributes and children, vClass and emissionClass set."""
    t = ET.Element("vType", id="moves_" + k.name())
    if template is not None:
        t.attrib.update({a: v for a, v in template.attrib.items()
                         if a not in ("id", "vClass", "emissionClass", "probability")})
        t.extend(copy.deepcopy(c) for c in template)
    t.set("vClass", VCLASS[k.sourceType])
    t.set("emissionClass", "MOVES/" + k.name())
    return t


def write_vtypes(path, mix, dist_id, templates):
    """A vTypeDistribution with one vType per class: id moves_<class>, emissionClass MOVES/<class>."""
    root = ET.Element("additional")
    dist = ET.SubElement(root, "vTypeDistribution", id=dist_id)
    missing = set()
    for k, p in sorted(mix.items(), key=lambda kv: kv[0].name()):
        if k.sourceType not in VCLASS:
            raise FleetError("source type %d has no SUMO vehicle class" % k.sourceType)
        vclass = VCLASS[k.sourceType]
        template = templates.get(vclass)
        if templates and template is None and vclass not in missing:
            missing.add(vclass)
            print("warning: the templates file has no vType '%s': the vTypes of vClass %s get SUMO's defaults"
                  % (vclass, vclass), file=sys.stderr)
        dist.append(class_vtype(k, template))
        dist[-1].set("probability", "%.12g" % p)
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def write_classes(path, mix):
    """The class list as 'class,weight' lines, which the importer takes as --fleet."""
    with open(path, "w") as f:
        for k, p in sorted(mix.items(), key=lambda kv: kv[0].name()):
            f.write("%s,%.12g\n" % (k.name(), p))


def unit_hash(seed, veh_id):
    """A number in [0, 1) that depends only on the seed and the vehicle id."""
    return int.from_bytes(hashlib.sha256(("%s:%s" % (seed, veh_id)).encode()).digest()[:8], "big") / 2 ** 64


def make_picker(mix, seed):
    """A function veh_id -> class: the first class (in name order) whose cumulative share exceeds the vehicle's hash."""
    keys, cumulative, acc = [], [], 0.0
    for k, p in sorted(mix.items(), key=lambda kv: kv[0].name()):
        acc += p
        keys.append(k)
        cumulative.append(acc)

    def pick_for(veh_id):
        # a hash at or past the total (rounding) takes the last class
        return keys[min(bisect.bisect_right(cumulative, unit_hash(seed, veh_id)), len(keys) - 1)]
    return pick_for


def pick(mix, seed, veh_id):
    return make_picker(mix, seed)(veh_id)


# comments, CDATA and processing instructions are skipped whole; a tag runs to the first '>' outside a quoted
# attribute value ('>' is legal inside one)
_SCAN = re.compile(r"""<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<(vehicle|trip|flow)\b(?:[^>"']|"[^"]*"|'[^']*')*>""",
                   re.S)
_ATTR = re.compile(r"""(\s+([^\s=/>]+)\s*=\s*)(?:"([^"]*)"|'([^']*)')""")
_HERE = "\0variants\0"      # marks where the variant vTypes go


def _attr(tag, name):
    """The match of attribute name in an opening tag (group 1: up to the value; 3 or 4: the value), or None. The
    attributes are scanned in order, so text inside another attribute's value (note=" type='x'") is never matched."""
    for a in _ATTR.finditer(tag):
        if a.group(2) == name:
            return a
    return None


def read_routes(src):
    """The text of a route file, after checking that it is XML and holds no flows (which cannot be assigned types:
    a flow has no per-vehicle ids before the simulation, so the type could not be reproduced)."""
    ET.parse(src)       # fails loudly on a file that is not XML
    with open(src, encoding="utf-8") as f:
        text = f.read()
    flows = []
    for m in _SCAN.finditer(text):
        if m.group(1) == "flow":
            i = _attr(m.group(0), "id")
            flows.append(unescape((i.group(3) or i.group(4)) if i else "?"))
    if flows:
        raise FleetError("%d <flow> element(s) cannot be assigned types: a flow has no per-vehicle ids before the "
                         "simulation, so the type could not be reproduced. Use --vtypes (a vTypeDistribution) for "
                         "flows, or write the vehicles out explicitly. Flows: %s" % (len(flows), ", ".join(flows)))
    return text


def find_variants(types):
    """{variant id: (template id, suffix)} for the vTypes whose id is a template's id plus a suffix, where the
    templates are the vTypes named like a vClass of the fleet. The longest matching template id wins."""
    names = set(VCLASS.values())
    out = {}
    for vid in types:
        bases = [n for n in names if n in types and vid.startswith(n) and len(vid) > len(n)]
        if bases:
            base = max(bases, key=len)
            out[vid] = (base, vid[len(base):])
    return out


class _Variants:
    """The variant types of a route file: what each differs by from its template and the id of its MOVES version."""

    def __init__(self, types, templates):
        self.types, self.templates = types, templates
        self.found = find_variants(types)
        self.diffs = {}
        for v, (base, _) in self.found.items():
            b = types[base]
            attrs = {a: val for a, val in types[v].attrib.items() if a not in VARIANT_IDENTITY and b.get(a) != val}
            known = {ET.tostring(c) for c in b}
            self.diffs[v] = (attrs, [c for c in types[v] if ET.tostring(c) not in known])
        suffixes = defaultdict(set)
        for v, (_, suffix) in self.found.items():
            suffixes[suffix].add(repr((sorted(self.diffs[v][0].items()), [ET.tostring(c) for c in self.diffs[v][1]])))
        self.ambiguous = {s for s, sigs in suffixes.items() if len(sigs) > 1}

    def name(self, k, orig):
        template, suffix = self.found[orig]
        return "moves_" + k.name() + suffix + ("_" + template if suffix in self.ambiguous else "")

    def vtype(self, k, orig):
        """The MOVES class's vType plus the variant's differences."""
        t = class_vtype(k, self.templates.get(VCLASS[k.sourceType]))
        t.set("id", self.name(k, orig))
        attrs, kids = self.diffs[orig]
        t.attrib.update(attrs)
        t.extend(copy.deepcopy(c) for c in kids)
        return t


START_PARAM = '<param key="moves.start" value="true"/>'


def _first_edge(elem, routes):
    """The first edge of a vehicle or trip element (see the module doc)."""
    vid = elem.get("id")
    if elem.get("departEdge") is not None:
        raise FleetError("<%s %s> has departEdge '%s': --starts inner reads only the first edge of the route, so it "
                         "cannot decide" % (elem.tag, vid, elem.get("departEdge")))
    if elem.tag == "trip":
        if not elem.get("from"):
            raise FleetError("<trip %s> has no from edge" % vid)
        return elem.get("from")
    if any(c.tag == "routeDistribution" for c in elem):
        raise FleetError("<vehicle %s> has a route distribution: its first edge is not known before the "
                         "simulation, so --starts inner cannot decide" % vid)
    embedded = [c for c in elem if c.tag == "route"]
    if embedded:
        edges = embedded[0].get("edges")
    elif elem.get("route"):
        if elem.get("route") not in routes:
            raise FleetError("<vehicle %s> refers to route '%s', which the file does not define as a <route> "
                             "with edges (a route distribution?)" % (vid, elem.get("route")))
        edges = routes[elem.get("route")]
    else:
        raise FleetError("<vehicle %s> has neither a route nor a from edge" % vid)
    if not edges or not edges.split():
        raise FleetError("<vehicle %s> has a route without edges" % vid)
    return edges.split()[0]


def inner_origins(src, net_path):
    """The ids of the vehicles and trips of a route file whose first edge is not a fringe edge of the net."""
    import sumolib      # in-tree (tools/sumolib), found through the path set up above
    net = sumolib.net.readNet(net_path)
    root = ET.parse(src).getroot()
    routes = {r.get("id"): r.get("edges") for r in root.iter("route") if r.get("id") and r.get("edges")}
    marked = set()
    for elem in root.iter():
        if elem.tag not in ("vehicle", "trip"):
            continue
        first = _first_edge(elem, routes)
        if not net.hasEdge(first):
            raise FleetError("<%s %s> starts on edge '%s', which the net does not have"
                             % (elem.tag, elem.get("id"), first))
        if not net.getEdge(first).is_fringe() and not any(
                c.tag == "param" and c.get("key") == "moves.start" for c in elem):
            marked.add(elem.get("id"))
    return marked


def _mark_start(tag):
    """The text of a vehicle's opening tag, with the start param after it (a self-closing tag gets its end tag)."""
    name = re.search(r"<(\w+)", tag).group(1)
    if tag.endswith("/>"):
        return "%s>%s</%s>" % (tag[:-2].rstrip(), START_PARAM, name)
    return tag + START_PARAM


def assign_routes(src, dst, mix, seed, templates=None, keep_variants=False, marked=()):
    """Copy a route file, setting the type of every vehicle (and trip) by its id. Flows are refused.
    The vehicles whose ids are in marked also get the moves.start param.

    With keep_variants a vehicle whose type is a variant of a template (see the module doc) gets the variant of its
    MOVES class instead, and those vTypes are written into the output before the first vehicle."""
    text = read_routes(src)
    pick_for = make_picker(mix, seed)
    templates = templates or {}
    types = read_templates(src)
    types.update(templates)
    variants = _Variants(types, templates)
    used, dropped, first = {}, set(), []

    def repl(m):
        if m.group(1) is None:
            return m.group(0)               # comment
        tag = m.group(0)
        i = _attr(tag, "id")
        if not i:
            raise FleetError("<%s> without an id: %s" % (m.group(1), tag))
        veh_id = unescape(i.group(3) if i.group(3) is not None else i.group(4))
        k = pick_for(veh_id)
        value = "moves_" + k.name()
        old = _attr(tag, "type")
        orig = unescape(old.group(3) if old.group(3) is not None else old.group(4)) if old else None
        if orig in variants.found:
            if keep_variants:
                value = variants.name(k, orig)
                used[value] = (k, orig)
            else:
                dropped.add(orig)
        if old:
            tag = '%s%s"%s"%s' % (tag[:old.start()], old.group(1), escape(value), tag[old.end():])
        if not first and keep_variants:
            first.append(m.start())
            tag = _HERE + tag
        if not old:
            tag = re.sub(r"\s*(/?>)$", lambda t: ' type="%s"%s' % (escape(value), t.group(1)), tag)
        return _mark_start(tag) if veh_id in marked else tag

    result = _SCAN.sub(repl, text)      # all of it before the destination is touched: src may be dst
    if dropped:
        print("warning: vehicles of the type(s) %s have variants of a template type whose differences the "
              "assignment drops; --keep-variants carries them over" % ", ".join(sorted(dropped)), file=sys.stderr)
    block = ""
    if used:
        indent = re.search(r"[ \t]*$", result[:result.index(_HERE)]).group(0)
        elements = [variants.vtype(*used[n]) for n in sorted(used)]
        for t in elements:
            ET.indent(t, space="    ")
        block = "".join(ET.tostring(t, encoding="unicode").replace("\n", "\n" + indent) + "\n" + indent
                        for t in elements)
    result = result.replace(_HERE, block)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(dst)), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(result)
        umask = os.umask(0)
        os.umask(umask)
        # mkstemp makes the file private: give it the mode the destination has, or a new file's usual one
        os.chmod(tmp, os.stat(dst).st_mode & 0o777 if os.path.exists(dst) else 0o666 & ~umask)
        os.replace(tmp, dst)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def parse_args(argv):
    p = argparse.ArgumentParser(
        description="MOVES-proportioned SUMO vehicle types for an urban arterial (MOVES road type 5), from EPA's "
                    "MOVES default database. --assign-routes gives each <vehicle> and <trip> a type by a hash of "
                    "seed and vehicle id, so a vehicle keeps its type whatever the file order or scenario. "
                    "<flow> elements have no stable per-vehicle ids before the simulation: they are refused "
                    "(error, exit 1) and no output is written.")
    p.add_argument("--dump", required=True, help="MOVES default database dump (.sql or .zip)")
    p.add_argument("--year", type=int, required=True, help="calendar year (a base year of the database)")
    p.add_argument("--month", type=int, choices=range(1, 13), metavar="1-12",
                   help="use the source type shares of this month and --day-type instead of the whole year")
    p.add_argument("--day-type", choices=sorted(DAY_TYPES), help="weekday or weekend, with --month")
    p.add_argument("--county-db", help="county database dump overriding the default activity tables")
    p.add_argument("--templates", help="vTypes file; the vType whose id is the vClass name supplies the attributes")
    p.add_argument("--vtypes", help="write a vTypeDistribution with one vType per class to this file")
    p.add_argument("--dist-id", default="moves_fleet", help="id of the vTypeDistribution (default %(default)s)")
    p.add_argument("--assign-routes", nargs=2, metavar=("IN.rou.xml", "OUT.rou.xml"),
                   help="write a copy of the route file with a MOVES type on each vehicle")
    p.add_argument("--seed", type=int, help="seed for --assign-routes")
    p.add_argument("--keep-variants", action="store_true",
                   help="with --assign-routes, give vehicles of a variant type (passenger_L of passenger, ...) the "
                        "variant of their MOVES class (moves_<class>_L) with the variant's own attributes, and write "
                        "the variants used into the output (see the module doc)")
    p.add_argument("--starts", choices=("none", "inner"), default="none",
                   help="with --assign-routes, inner marks the vehicles departing from a non-fringe edge of --net as "
                        "starts (param moves.start; a dead-end first edge counts as fringe, a vehicle with "
                        "departEdge is refused); none (default) marks nothing")
    p.add_argument("--net", help="net file for --starts inner")
    p.add_argument("--classes-out", help="write 'class,weight' lines (the importer's --fleet format)")
    p.add_argument("--exclude-unvalidated", action=argparse.BooleanOptionalAction, default=True,
                   help="drop fuel-cell classes (engTech 40), whose rates the import does not validate, and "
                        "renormalize within each source type (default on)")
    a = p.parse_args(argv)
    if not (a.vtypes or a.assign_routes or a.classes_out):
        p.error("give at least one of --vtypes, --assign-routes and --classes-out")
    if (a.month is None) != (a.day_type is None):
        p.error("--month and --day-type go together")
    if a.assign_routes and a.seed is None:
        p.error("--assign-routes needs --seed")
    if a.keep_variants and not a.assign_routes:
        p.error("--keep-variants needs --assign-routes")
    if a.starts == "inner" and not a.net:
        p.error("--starts inner needs --net")
    if a.starts == "inner" and not a.assign_routes:
        p.error("--starts inner needs --assign-routes")
    return a


def main(argv=None):
    a = parse_args(sys.argv[1:] if argv is None else argv)
    exclude = {FUEL_CELL_ENGTECH} if a.exclude_unvalidated else set()
    when = {"month": a.month, "day": DAY_TYPES[a.day_type] if a.day_type else None}
    try:
        county = movesdb.open_dump(a.county_db) if a.county_db else None
        with movesdb.open_dump(a.dump) as db:
            mix = fleet_mix(db, a.year, 5, exclude, county, **when)
            if exclude:
                full = fleet_mix(db, a.year, 5, (), county, **when)
                dropped = sum(v for k, v in full.items() if k.engTech in exclude)
                print("excluded engTech 40 (fuel cell, unvalidated) classes: %.4f%% of the fleet mix; the remaining "
                      "classes are renormalized within each source type" % (100.0 * dropped))
            templates = read_templates(a.templates) if a.templates else {}
            if a.assign_routes:
                read_routes(a.assign_routes[0])     # refuse a bad route file before any output file is written
                marked = inner_origins(a.assign_routes[0], a.net) if a.starts == "inner" else ()
            if a.vtypes:
                write_vtypes(a.vtypes, mix, a.dist_id, templates)
            if a.classes_out:
                write_classes(a.classes_out, mix)
            if a.assign_routes:
                assign_routes(a.assign_routes[0], a.assign_routes[1], mix, a.seed, templates, a.keep_variants, marked)
    except (FleetError, ValueError, OSError, KeyError, ET.ParseError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
