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

# @file    gtfsmodes.py
# @author  Jakob Erdmann
# @date    2026-10-01

# ----------------------- gtfs, osm and sumo modes ----------------------------
OSM2SUMO_MODES = {
    'bus': 'bus',
    'train': 'rail',
    'tram': 'tram',
    'light_rail': 'rail_urban',
    'monorail': 'rail_urban',
    'subway': 'subway',
    'aerialway': 'cable_car',
    'funicular': 'cable_car',
    'ferry': 'ship',
    'aeroway': 'aircraft',
    'taxi': 'taxi',
    'trolleybus': 'bus'  # Assume trolleybus access to edges is the same as for bus vehicles
}
GTFS2OSM_MODES = {}
# https://developers.google.com/transit/gtfs/reference/extended-route-types
for i in range(100, 118):
    GTFS2OSM_MODES[str(i)] = 'train'
for i in range(200, 210):
    GTFS2OSM_MODES[str(i)] = 'bus'  # actually coach but OSM does not distinguish this
for i in range(700, 717):
    GTFS2OSM_MODES[str(i)] = 'bus'
for i in range(900, 907):
    GTFS2OSM_MODES[str(i)] = 'tram'
for i in range(1300, 1308):
    GTFS2OSM_MODES[str(i)] = 'tram'
for i in range(1500, 1508):
    GTFS2OSM_MODES[str(i)] = 'taxi'

GTFS2OSM_MODES.update({
    # https://developers.google.com/transit/gtfs/reference/#routestxt
    '0':  'tram',
    '1':  'subway',
    '2':  'train',
    '3':  'bus',
    '4':  'ferry',
    '5':  'tram',
    '6':  'aerialway',
    '7':  'funicular',
    '11': 'trolleybus',  # used in Pilsen
    '12': 'monorail',
    # https://developers.google.com/transit/gtfs/reference/extended-route-types
    '108':  'light_rail',
    '109':  'train',        # S-Bahn (light_rail with option --sbahn-is-light-rail needed for Berlin, Hamburg)
    '400':  'subway',       # actually train but used for U-Bahn in Hamburg
    '401':  'train',
    '402':  'subway',       # U-Bahn
    '403':  'train',
    '404':  'train',
    '405':  'monorail',
    '800':  'trolleybus',  # used in Prague, as per Extended GTFS Route Types
    '1000': 'ferry',        # Faehre
    '1100': 'aeroway',
    '1200': 'ferry',        # Faehre
    '1400': 'funicular',
    # '1700': 'misc',
    '1702': 'horse',
    # modes used by hafas
    's': 'train',
    'RE': 'train',
    'RB': 'train',
    'IXB': 'train',        # tbd
    'ICE': 'train',
    'IC': 'train',
    'IRX': 'train',        # tbd
    'EC': 'train',
    'NJ': 'train',        # tbd
    'RHI': 'train',        # tbd
    'DPN': 'train',        # tbd
    'SCH': 'train',        # tbd
    'Bsv': 'train',        # tbd
    'KAT': 'train',        # tbd
    'AIR': 'train',        # tbd
    'DPS': 'train',        # tbd
    'lt': 'train',  # tbd
    'BUS': 'bus',        # tbd
    'Str': 'tram',        # tbd
    'DPF': 'train',        # tbd
})

SUMO_DECEL = {
    'bus': 4.5,
    'rail': 1.0,
    'tram': 1.3,
    'rail_urban': 1.3,
    'subway': 1.3,
    'cable_car': 1.3,
    'ship': 0.15,
    'taxi': '4.5',
    'aircraft': '4.5',
}
