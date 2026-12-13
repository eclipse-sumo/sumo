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

# @file    osm.py
# @author  Mark Colley

"""Read complete administrative OpenStreetMap boundaries as SUMO districts."""

from collections import defaultdict
import sys
import xml.etree.ElementTree as ET

from rtree.index import Index
from shapely.errors import ShapelyError
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize_full, unary_union

from . import net, openz, xml


def _elements(files, kind):
    for path in files:
        with openz(path, "rb") as source:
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
                        if element.tag == kind and element.get("action") != "delete":
                            yield element
                        root.clear()
                    depth -= 1


def _rings(member_ids, ways, points):
    lines = [LineString([points[node] for node in ways[ref]]) for ref in member_ids]
    polygons, cuts, dangles, invalid = polygonize_full(lines)
    if any(not part.is_empty for part in (cuts, dangles, invalid)):
        raise ValueError("Boundary ways do not form closed rings")
    return [Polygon(part.exterior) for part in polygons.geoms]


def _boundary(members, ways, points):
    outer_ids, inner_ids = [], []
    for member in members:
        role = member.get("role", "")
        if role in ("label", "admin_centre", "subarea"):
            continue
        if member.get("type") != "way" or role not in ("", "outer", "inner"):
            raise ValueError("Unsupported boundary member")
        member_ids = inner_ids if role == "inner" else outer_ids
        member_ids.append(member.get("ref"))

    outer = _rings(outer_ids, ways, points)
    if not outer:
        raise ValueError("No outer ring")
    holes = defaultdict(list)
    for hole in _rings(inner_ids, ways, points):
        containers = [(polygon.area, index) for index, polygon in enumerate(outer) if polygon.covers(hole)]
        if not containers:
            raise ValueError("Inner ring lies outside the boundary")
        _, index = min(containers)
        holes[index].append(hole.exterior)
    districts = [Polygon(polygon.exterior, holes[index]) for index, polygon in enumerate(outer)]
    if any(not district.is_valid for district in districts):
        raise ValueError("Invalid boundary polygon")
    return unary_union(districts)


def writeDistricts(net_file, osm_files, admin_level, output):
    network = net.readNet(net_file, withConnections=False, withFoes=False)
    network.getGeoProj()
    relations = {}
    required_ways = set()
    for relation in _elements(osm_files, "relation"):
        tags = {tag.get("k"): tag.get("v") for tag in relation.findall("tag")}
        if tags.get("boundary") == "administrative" and tags.get("admin_level") == str(admin_level):
            members = relation.findall("member")
            relations[relation.get("id")] = tags.get("name", ""), members
            required_ways.update(member.get("ref") for member in members if member.get("type") == "way")
    ways = {way.get("id"): [node.get("ref") for node in way.findall("nd")]
            for way in _elements(osm_files, "way") if way.get("id") in required_ways}
    required_nodes = {node for refs in ways.values() for node in refs}
    points = {node.get("id"): network.convertLonLat2XY(float(node.get("lon")), float(node.get("lat")))
              for node in _elements(osm_files, "node") if node.get("id") in required_nodes}

    edges = network.getEdges(withInternal=False)
    edge_index = Index()
    for i, edge in enumerate(edges):
        edge_index.insert(i, edge.getBoundingBox(includeJunctions=False))
    districts = []
    for relation_id, (name, members) in sorted(relations.items()):
        try:
            area = _boundary(members, ways, points)
        except KeyError as error:
            print("Warning: Skipping administrative boundary relation '%s'. Missing node or way '%s'." %
                  (relation_id, error.args[0]), file=sys.stderr)
            continue
        except (ValueError, ShapelyError) as error:
            print("Warning: Skipping administrative boundary relation '%s'. %s." %
                  (relation_id, error), file=sys.stderr)
            continue
        matches = sorted(edges[i].getID() for i in edge_index.intersection(area.bounds)
                         if area.intersection(LineString(edges[i].getShape(includeJunctions=False))).length > 0)
        if matches:
            districts.append((relation_id, name, matches))

    with openz(output, "w", encoding="utf-8") as taz_file:
        xml.writeHeader(taz_file, "$Id$", "tazs", "taz_file.xsd")
        for relation_id, name, matches in districts:
            attrs = ' id="osm-relation-%s" edges=%s' % (relation_id, xml.quoteattr(" ".join(matches)))
            if name:
                attrs += " name=" + xml.quoteattr(name)
            taz_file.write("    <taz%s>\n" % attrs)
            taz_file.write('        <param key="admin_level" value="%s"/>\n' % admin_level)
            taz_file.write("    </taz>\n")
        taz_file.write("</tazs>\n")
