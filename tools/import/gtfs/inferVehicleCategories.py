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

# @file    inferVehicleCategories.py
# @author  Mark Colley
# @date    2026-12-11

"""Infer public transport service categories from a GTFS feed."""

import argparse
import copy
import os
import re
import shutil
import tempfile
import zipfile

import pandas as pd


CATEGORY_ID = 'vehicle_category_id'
CATEGORY_NAME = 'vehicle_category_name'

# https://developers.google.com/transit/gtfs/reference/extended-route-types
TYPE_CATEGORIES = {
    '0': 'Tram', '1': 'Metro', '4': 'Ferry', '5': 'Tram',
    '101': 'High-speed rail', '102': 'Intercity rail', '103': 'Interregional rail',
    '105': 'Night train', '106': 'Regional rail', '107': 'Tourist railway',
    '108': 'Rail shuttle', '109': 'Suburban rail', '110': 'Replacement rail',
    '200': 'Coach', '201': 'International coach', '202': 'National coach',
    '203': 'Coach shuttle', '204': 'Regional coach',
    '401': 'Metro', '402': 'Metro', '405': 'Monorail',
    '701': 'Regional bus', '702': 'Express bus', '705': 'Night bus',
    '710': 'Sightseeing bus', '711': 'Shuttle bus', '712': 'School bus',
    '714': 'Rail replacement bus', '715': 'Demand-responsive bus',
    '900': 'Tram', '1000': 'Water transport', '1200': 'Ferry',
}

RAIL_CODES = {'ICE': 'High-speed rail', 'IC': 'Intercity rail', 'EC': 'Intercity rail',
              'RE': 'Regional rail', 'RB': 'Regional rail', 'NJ': 'Night train'}
RAIL_TYPES = {'2', '100', '113', '400', '403', '404', *RAIL_CODES, 'S'}
BUS_TYPES = {'3', '700', '703', '704', '716'}
NAME_RULES = {
    'rail': ((r'^s(?:-bahn\b|\s*\d)', 'Suburban rail'),
             (r'^u(?:-bahn\b|\s*\d)|\b(?:m[eÃƒÂ©]tro|subway)\b', 'Metro'),
             (r'\bnight\b', 'Night train'),
             (r'\bshuttle\b', 'Rail shuttle'),
             (r'\bexpress\b', 'Express rail')),
    'bus': ((r'\b(?:brt|bus rapid transit)\b|^brt\s*\d', 'Bus rapid transit'),
            (r'\bnight\b', 'Night bus'),
            (r'\bshuttle\b', 'Shuttle bus'),
            (r'\b(?:exp|express)\b|^exp\s*\d', 'Express bus'),
            (r'\b(?:ltd|limited)\b|^ltd\s*\d', 'Limited-stop bus')),
}


def classify_route(route_type, names):
    route_type = route_type.strip().upper()
    category = TYPE_CATEGORIES.get(route_type)
    if category:
        return category
    if route_type in RAIL_CODES:
        return RAIL_CODES[route_type]
    if route_type == 'S':
        return 'Suburban rail'
    if route_type in RAIL_TYPES:
        mode = 'rail'
    elif route_type in BUS_TYPES:
        mode = 'bus'
    else:
        return None
    for name in names:
        name = name.strip()
        if mode == 'rail':
            code = re.match(r'[a-zA-Z]+(?=\d|\W|$)', name)
            if code and code[0].upper() in RAIL_CODES:
                return RAIL_CODES[code[0].upper()]
        for pattern, category in NAME_RULES[mode]:
            if re.search(pattern, name, flags=re.IGNORECASE):
                return category
    return None


def sanitize_id(s):
    return re.sub(r"[ \t\n\r|\\;,'\"<>&]+", "_", str(s).strip())


def read_table(feed, name, columns=None):
    if name not in feed.namelist():
        return pd.DataFrame()
    with feed.open(name) as stream:
        return pd.read_csv(stream, dtype=str, keep_default_na=False,
                           usecols=None if columns is None else lambda column: column in columns)


def infer_vehicle_categories(feed, routes, trips, stop_times):
    """Fill missing route category IDs and return the new category definitions."""
    categories = {}
    reserved = set()
    for table, columns in (
            (routes, [CATEGORY_ID]),
            (trips, [CATEGORY_ID]),
            (stop_times, [CATEGORY_ID]),
            (read_table(feed, 'vehicle_categories.txt', [CATEGORY_ID]), [CATEGORY_ID]),
            (read_table(feed, 'vehicle_couplings.txt', ['parent_id', 'child_id']), ['parent_id', 'child_id'])):
        for column in columns:
            if column in table:
                reserved.update(sanitize_id(value) for value in table[column].dropna().unique())

    for idx, route in routes.fillna('').iterrows():
        if route.get(CATEGORY_ID, '').strip():
            continue
        category = classify_route(route['route_type'], [route.get(field, '') for field in
                                                        ('route_short_name', 'route_long_name', 'route_desc')])
        if category is None:
            continue
        if category not in categories:
            base = 'inferred_' + re.sub(r'[^a-z]+', '_', category.lower()).strip('_')
            category_id = base
            suffix = 2
            while category_id in reserved:
                category_id = '%s_%s' % (base, suffix)
                suffix += 1
            reserved.add(category_id)
            categories[category] = category_id
        routes.loc[idx, CATEGORY_ID] = categories[category]
    return pd.DataFrame([(category_id, name) for name, category_id in categories.items()],
                        columns=[CATEGORY_ID, CATEGORY_NAME])


def enrich_archive(input_path, output_path):
    # Write beside the destination so replacing it works even for in-place updates.
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(output_path))) as tmp_dir:
        tmp_path = os.path.join(tmp_dir, 'feed.zip')
        with zipfile.ZipFile(input_path) as source:
            routes = read_table(source, 'routes.txt')
            inferred = infer_vehicle_categories(source, routes,
                                                read_table(source, 'trips.txt', [CATEGORY_ID]),
                                                read_table(source, 'stop_times.txt', [CATEGORY_ID]))
            changed = {}
            if not inferred.empty:
                categories = read_table(source, 'vehicle_categories.txt')
                changed = {'routes.txt': routes, 'vehicle_categories.txt': pd.concat(
                    (categories, inferred), ignore_index=True)}
            with zipfile.ZipFile(tmp_path, 'w', compression=zipfile.ZIP_DEFLATED) as target:
                target.comment = source.comment
                for info in source.infolist():
                    if info.filename not in changed:
                        with source.open(info) as src, target.open(copy.copy(info), 'w') as dst:
                            shutil.copyfileobj(src, dst)
                for name, table in changed.items():
                    target.writestr(name, table.to_csv(index=False))
        os.replace(tmp_path, output_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gtfs', required=True, help='input GTFS archive')
    parser.add_argument('--output-file', required=True, help='GTFS archive with inferred vehicle categories')
    options = parser.parse_args()
    enrich_archive(options.gtfs, options.output_file)


if __name__ == '__main__':
    main()
