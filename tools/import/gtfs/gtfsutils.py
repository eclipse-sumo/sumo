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

# @file    gtfsutils.py
# @author  Jakob Erdmann
# @date    2026-10-01

"""
Helper functions for gtfs2pt.py
"""

import os
import re
import sys
import datetime
import time
import hashlib
from collections import Counter, defaultdict

# from pprint import pprint

import zipfile
import pandas as pd
pd.options.mode.chained_assignment = None  # default='warn'

sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa
from sumolib.miscutils import benchmark  # noqa
import coupling  # noqa
from inferVehicleCategories import CATEGORY_ID, classify_route, infer_vehicle_categories, read_table, sanitize_id  # noqa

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

RAIL_SERVICES = ('high_speed', 'long_distance', 'regional', 'commuter')
RELATED_RAIL_SERVICES = {
    'high_speed': frozenset(['long_distance']),
    'long_distance': frozenset(['high_speed']),
}
# services of the categories which classify_route derives from the route type
CATEGORY_RAIL_SERVICE = {
    'High-speed rail': 'high_speed',
    'Intercity rail': 'long_distance',
    'Interregional rail': 'long_distance',
    'Night train': 'long_distance',
    'Regional rail': 'regional',
    'Suburban rail': 'commuter',
}
# route types which classify_route does not assign to one of the categories above
GTFS_ROUTE_TYPE_RAIL_SERVICE = {
    '104': 'long_distance',
    '107': 'regional',
    '401': 'commuter',
    '403': 'commuter',
    '404': 'commuter',
    'IRX': 'long_distance',
    'DPF': 'long_distance',
    'DPN': 'regional',
}
_RAIL_SERVICE_KEYWORD_PATTERNS = (
    ('high_speed', re.compile(r'(?:^|[^a-z0-9])(high[-_ ]?speed|schnellfahr)(?:$|[^a-z0-9])', re.IGNORECASE)),
    ('long_distance', re.compile(
        r'(?:^|[^a-z0-9])(long[-_ ]?distance|intercity|fernverkehr|nightjet|sleeper)(?:$|[^a-z0-9])', re.IGNORECASE)),
    ('commuter', re.compile(r'(?:^|[^a-z0-9])(commuter|suburban|s[-_ ]?bahn)(?:$|[^a-z0-9])', re.IGNORECASE)),
    ('regional', re.compile(r'(?:^|[^a-z0-9])(regional\w*|nahverkehr)(?:$|[^a-z0-9])', re.IGNORECASE)),
)
_RAIL_SERVICE_PREFIX_PATTERNS = (
    ('high_speed', re.compile(r'^(?:ICE|ECE|TGV|RJX|RJ|EST|THA|AVE|HST)(?:\b|[\s\d_-]|$)', re.IGNORECASE)),
    ('regional', re.compile(r'^(?:IRE|RE|RB|MEX|FEX|RRX|TER|DPN|RS)(?:\b|[\s\d_-]|$)', re.IGNORECASE)),
    ('long_distance', re.compile(r'^(?:IC|EC|EN|NJ|FLX|IR|DPF)(?:\b|[\s\d_-]|$)', re.IGNORECASE)),
    ('commuter', re.compile(r'^(?:RER)(?:\b|[\s\d_-]|$)', re.IGNORECASE)),
)
_RAIL_SINGLE_LETTER_PATTERNS = (
    ('commuter', re.compile(r'^S\s*\d', re.IGNORECASE)),
    ('regional', re.compile(r'^R\s*\d', re.IGNORECASE)),
)


def _infer_rail_service_from_text(text, allow_single_letter=False):
    if not text or pd.isna(text):
        return None
    s = str(text).strip()
    if not s:
        return None
    for service, pattern in _RAIL_SERVICE_KEYWORD_PATTERNS:
        if pattern.search(s):
            return service
    for service, pattern in _RAIL_SERVICE_PREFIX_PATTERNS:
        if pattern.match(s):
            return service
    if allow_single_letter:
        for service, pattern in _RAIL_SINGLE_LETTER_PATTERNS:
            if pattern.match(s):
                return service
    return None


def infer_rail_service(route_type, route_short_name="", vehicle_category_id="", vehicle_category_name=""):
    rt = "" if route_type is None or pd.isna(route_type) else str(route_type).strip()
    service = GTFS_ROUTE_TYPE_RAIL_SERVICE.get(rt) or CATEGORY_RAIL_SERVICE.get(classify_route(rt, []))
    if service is not None:
        return service
    for text in (vehicle_category_id, vehicle_category_name):
        service = _infer_rail_service_from_text(text, allow_single_letter=False)
        if service is not None:
            return service
    return _infer_rail_service_from_text(route_short_name, allow_single_letter=True)


def parse_rail_routing_type(routing_type):
    if not routing_type:
        return None, frozenset()
    parts = routing_type.split(":", 1)
    if parts[0] not in ("0", "1", "2", "3", "4"):
        return None, frozenset()
    base_prio = int(parts[0])
    if len(parts) == 2 and parts[1]:
        services = frozenset(tok for tok in parts[1].split("+") if tok)
    else:
        services = frozenset()
    return base_prio, services


def build_rail_preferences(rp_factor, net_routing_types, train_service=None):
    def level_to_pref(level):
        alpha = (4.0 - level) / 4.0
        return alpha * 1.0 / (1.0 + rp_factor) + (1.0 - alpha)

    parsed_net = []
    has_service_rt = False
    for rt in sorted(net_routing_types):
        base_prio, edge_services = parse_rail_routing_type(rt)
        if base_prio is not None and edge_services:
            has_service_rt = True
            parsed_net.append((rt, base_prio, edge_services))

    prefs = {}
    for i in range(5):
        level = 3.5 if (train_service is not None and i == 4 and has_service_rt) else float(i)
        prefs[str(i)] = level_to_pref(level)

    related = RELATED_RAIL_SERVICES.get(train_service, frozenset())
    for rt, base_prio, edge_services in parsed_net:
        if train_service is None or train_service in edge_services:
            level = float(base_prio)
        elif related & edge_services:
            level = max(0.0, float(base_prio) - 0.25)
        else:
            level = min(float(base_prio), 1.0)
        prefs[rt] = level_to_pref(level)
    return prefs


def sha256hash(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


VEHICLE_CATEGORY_COLUMNS = ("vehicle_category_id", "vehicle_category_name", "person_capacity")
MERGED_ID_COLUMNS = ("trip_id", "route_id", "stop_id", "block_id", "vehicle_category_id")


def concatFeeds(feeds):
    if len(feeds) == 1:
        return feeds[0]
    merged = pd.concat(feeds, ignore_index=True)
    for column in VEHICLE_CATEGORY_COLUMNS:
        if column in merged:
            merged[column] = merged[column].fillna("")
    return merged


def getJoinedBlockIDs(feeds, joinBlocks):
    if not joinBlocks or len(feeds) == 1:
        return None
    return [
        set(frame.groupby("block_id").trip_id.nunique().loc[lambda sizes: sizes > 1].index) - {""}
        if "block_id" in frame else set()
        for frame in feeds
    ]


def getFeedIDMaps(feeds, columns, joinedBlocks=None):
    """Find IDs shared by feeds and allocate distinct replacements in input order."""
    if len(feeds) <= 1:
        return [{} for _ in feeds]
    ids = [
        {column: {value for frame in frames if column in frame
                  for value in frame[column].dropna().unique() if value}
         for column in columns}
        for frames in feeds
    ]
    counts = {column: Counter(value for feed in ids for value in feed[column]) for column in columns}
    used = {column: set(counts[column]) for column in columns}
    if joinedBlocks is not None:
        # Joined blocks can become vehicle IDs, just like trips.
        blockCounts = Counter(value for blocks in joinedBlocks for value in blocks)
        used["trip_id"].update(used["block_id"])
        used["block_id"] = used["trip_id"]
    maps = []
    for index, feed in enumerate(ids):
        mapping = {}
        for column in columns:
            shared = {value for value in feed[column] if counts[column][value] > 1}
            if joinedBlocks is not None and column == "trip_id":
                shared.update(value for value in feed[column] if blockCounts[value] > (value in joinedBlocks[index]))
            if joinedBlocks is not None and column == "block_id":
                shared.update(value for value in joinedBlocks[index]
                              if counts["trip_id"][value] > (value in feed["trip_id"]))
            if shared:
                replacements = {}
                for value in sorted(shared):
                    replacement = "feed%d.%s" % (index + 1, value)
                    suffix = 1
                    while replacement in used[column]:
                        replacement = "feed%d#%d.%s" % (index + 1, suffix, value)
                        suffix += 1
                    used[column].add(replacement)
                    replacements[value] = replacement
                mapping[column] = replacements
        maps.append(mapping)
    return maps


def applyFeedIDMap(frame, mapping):
    for column, replacements in mapping.items():
        if column in frame:
            frame[column] = frame[column].map(lambda value: replacements.get(value, value))


def getFeedIDOrigins(mappings):
    """Record which IDs were generated, separately for each GTFS column."""
    origins = {}
    for mapping in mappings:
        for column, replacements in mapping.items():
            origins.setdefault(column, {}).update((new, old) for old, new in replacements.items())
    return origins


def getOutputIDMap(ids, preferredIDs):
    """Restore an original ID when exactly one emitted object can use it."""
    if not preferredIDs:
        return {}
    ids = set(ids)
    counts = Counter(preferredIDs.get(value, value) for value in ids)
    return {value: original for value, original in preferredIDs.items()
            if value in ids and original not in ids and counts[original] == 1}


def _parse_nonneg_int(val):
    if val is None or pd.isna(val):
        return None
    s = str(val).strip()
    if not s:
        return None
    try:
        v = int(round(float(s)))
        return v if v >= 0 else None
    except ValueError:
        return None


def _extract_row_capacity(row, columns):
    for col in ('max_capacity', 'person_capacity', 'capacity', 'total_capacity', 'capacity_full'):
        if col in columns:
            v = _parse_nonneg_int(row[col])
            if v is not None:
                return v
    parts = []
    for col in ('seating_capacity', 'seated_capacity', 'capacity_seated'):
        if col in columns:
            v = _parse_nonneg_int(row[col])
            if v is not None:
                parts.append(v)
                break
    for col in ('standing_capacity', 'folding_seats'):
        if col in columns:
            v = _parse_nonneg_int(row[col])
            if v is not None:
                parts.append(v)
    return sum(parts) if parts else None


def _resolve_override(df, col, fallback_col):
    if col in df.columns and fallback_col in df.columns:
        primary = df[col].fillna('').astype(str).str.strip()
        fallback = df[fallback_col].fillna('').astype(str).str.strip()
        df[col] = primary.where(primary != '', fallback)
        del df[fallback_col]
    elif fallback_col in df.columns:
        df[col] = df[fallback_col].fillna('').astype(str).str.strip()
        del df[fallback_col]
    elif col in df.columns:
        df[col] = df[col].fillna('').astype(str).str.strip()


def load_vehicle_categories(gtfsZip):
    names = set(gtfsZip.namelist())
    if 'vehicle_categories.txt' not in names and 'vehicle_couplings.txt' not in names:
        return None
    cat_names = {}
    direct_caps = {}
    if 'vehicle_categories.txt' in names:
        vc_df = pd.read_csv(gtfsZip.open('vehicle_categories.txt'), keep_default_na=False, dtype=str)
        if 'vehicle_category_id' in vc_df.columns:
            vc_cols = set(vc_df.columns)
            for _, row in vc_df.iterrows():
                cid = str(row['vehicle_category_id']).strip()
                if not cid or cid in cat_names:
                    continue
                cat_names[cid] = str(row['vehicle_category_name']).strip() if 'vehicle_category_name' in vc_cols else ''
                direct_caps[cid] = _extract_row_capacity(row, vc_cols)

    children = defaultdict(list)
    if 'vehicle_couplings.txt' in names:
        cpl_df = pd.read_csv(gtfsZip.open('vehicle_couplings.txt'), keep_default_na=False, dtype=str)
        if 'parent_id' in cpl_df.columns and 'child_id' in cpl_df.columns:
            has_seq = 'child_sequence' in cpl_df.columns
            raw_children = defaultdict(list)
            for idx, row in cpl_df.iterrows():
                pid = str(row['parent_id']).strip()
                chid = str(row['child_id']).strip()
                if not pid or not chid:
                    continue
                seq = _parse_nonneg_int(row['child_sequence']) if has_seq else idx
                raw_children[pid].append((idx if seq is None else seq, chid))
                cat_names.setdefault(pid, '')
                direct_caps.setdefault(pid, None)
            for pid, items in raw_children.items():
                children[pid] = [chid for _, chid in sorted(items)]

    def resolve_cap(cid, depth=0, visited=()):
        if direct_caps.get(cid) is not None:
            return direct_caps[cid]
        if depth >= 3 or cid in visited or cid not in children:
            return None
        sub_caps = [resolve_cap(ch, depth + 1, visited + (cid,)) for ch in children[cid]]
        if sub_caps and all(c is not None for c in sub_caps):
            return sum(sub_caps)
        return None

    rows = []
    for cid in cat_names:
        cap = resolve_cap(cid)
        rows.append({
            'vehicle_category_id': cid,
            'vehicle_category_name': cat_names[cid],
            'person_capacity': '' if cap is None else str(cap),
        })
    return pd.DataFrame(rows, columns=['vehicle_category_id', 'vehicle_category_name', 'person_capacity'])


def normalize_vehicle_categories_df(df):
    if 'vehicle_category_id' not in df.columns:
        return df
    df['vehicle_category_id'] = df['vehicle_category_id'].fillna('').astype(str).str.strip()
    if 'vehicle_category_name' in df.columns:
        df['vehicle_category_name'] = df['vehicle_category_name'].fillna('').astype(str).str.strip()
    else:
        df['vehicle_category_name'] = ''
    cols = set(df.columns)
    cap_cols = {
        'max_capacity', 'person_capacity', 'capacity', 'total_capacity', 'capacity_full',
        'seating_capacity', 'seated_capacity', 'capacity_seated', 'standing_capacity', 'folding_seats'
    }
    if cols & cap_cols:
        caps = []
        for _, row in df.iterrows():
            v = _extract_row_capacity(row, cols)
            caps.append('' if v is None else str(v))
        df['person_capacity'] = caps
    else:
        df['person_capacity'] = ''
    return df


def register_vtype(vtypes, mode, cat_id="", person_capacity="", category_name=""):
    vclass = OSM2SUMO_MODES[mode]
    vtype_id = sanitize_id(cat_id) if cat_id else ""
    if not vtype_id:
        vtypes.setdefault(mode, (vclass, "", ""))
        return mode
    if vtype_id in OSM2SUMO_MODES or (vtype_id in vtypes and vtypes[vtype_id][0] != vclass):
        vtype_id = "%s_%s" % (mode, vtype_id)
    if vtype_id in vtypes:
        old_vclass, old_cap, old_name = vtypes[vtype_id]
        vtypes[vtype_id] = (old_vclass, old_cap or person_capacity, old_name or category_name)
    else:
        vtypes[vtype_id] = (vclass, person_capacity, category_name)
    return vtype_id


def _load_category_ids(gtfsZip, name, table):
    # Identifiers such as "NA" are valid GTFS values. The standard parser treats them as nulls.
    if CATEGORY_ID in table and table[CATEGORY_ID].hasnans:
        ids = read_table(gtfsZip, name, [CATEGORY_ID])[CATEGORY_ID]
        table[CATEGORY_ID] = table[CATEGORY_ID].fillna(ids)


@benchmark
def import_gtfs(options, gtfsZip, include_vehicle_categories=False, filename=None):
    """
    Imports the gtfs-data and filters it by the specified date and modes.
    """
    if options.verbose:
        print('Loading GTFS data "%s"' % (filename or options.gtfs))

    routes = pd.read_csv(gtfsZip.open('routes.txt'), dtype=str)
    stops = pd.read_csv(gtfsZip.open('stops.txt'), dtype=str)
    stop_times = pd.read_csv(gtfsZip.open('stop_times.txt'), dtype=str)
    trips = pd.read_csv(gtfsZip.open('trips.txt'), dtype=str)
    shapes = pd.read_csv(gtfsZip.open('shapes.txt'), dtype=str) if 'shapes.txt' in gtfsZip.namelist() else None
    calendar_dates = pd.read_csv(gtfsZip.open('calendar_dates.txt'), dtype=str)
    calendar = pd.read_csv(gtfsZip.open('calendar.txt'), dtype=str)

    veh_cats = load_vehicle_categories(gtfsZip) if include_vehicle_categories else None
    if include_vehicle_categories and getattr(options, 'inferVehicleCategories', False):
        _load_category_ids(gtfsZip, 'routes.txt', routes)
        _load_category_ids(gtfsZip, 'trips.txt', trips)
        _load_category_ids(gtfsZip, 'stop_times.txt', stop_times)
        inferred = infer_vehicle_categories(gtfsZip, routes, trips, stop_times)
        if not inferred.empty:
            inferred['person_capacity'] = ''
            veh_cats = pd.concat((veh_cats, inferred), ignore_index=True)

    if 'trip_headsign' not in trips:
        trips['trip_headsign'] = ''
    if 'direction_id' not in trips:
        trips = discover_direction(routes, trips, stop_times)
    if 'route_short_name' not in routes:
        routes['route_short_name'] = routes['route_long_name']

    # for some obscure reason there are GTFS files which have the sequence index as a float
    stop_times['stop_sequence'] = stop_times['stop_sequence'].astype(float)

    # filter trips within given begin and end time
    # first adapt stop times to a single day (from 00:00:00 to 23:59:59)
    full_day = pd.to_timedelta("24:00:00")

    stop_times['arrival_fixed'] = pd.to_timedelta(stop_times.arrival_time)
    stop_times['departure_fixed'] = pd.to_timedelta(stop_times.departure_time)

    # avoid trimming trips starting before midnight but ending after
    fix_trips = stop_times[(stop_times['arrival_fixed'] >= full_day) &  # gg/ here i arrive at or after midnight
                           (stop_times['stop_sequence'] == stop_times['stop_sequence'].min())].trip_id.values.tolist()

    stop_times.loc[stop_times.trip_id.isin(fix_trips), 'arrival_fixed'] = stop_times.loc[stop_times.trip_id.isin(
        fix_trips), 'arrival_fixed'] % full_day
    stop_times.loc[stop_times.trip_id.isin(fix_trips), 'departure_fixed'] = stop_times.loc[stop_times.trip_id.isin(
        fix_trips), 'departure_fixed'] % full_day

    extra_stop_times = stop_times.loc[stop_times.arrival_fixed > full_day, ]
    extra_stop_times.loc[:, 'arrival_fixed'] = extra_stop_times.loc[:, 'arrival_fixed'] % full_day
    extra_stop_times.loc[:, 'departure_fixed'] = extra_stop_times.loc[:, 'departure_fixed'] % full_day
    extra_trips_id = extra_stop_times.trip_id.values.tolist()
    extra_stop_times.loc[:, 'trip_id'] = extra_stop_times.loc[:, 'trip_id'] + ".trimmed"
    stop_times = pd.concat((stop_times, extra_stop_times))

    extra_trips = trips.loc[trips.trip_id.isin(extra_trips_id), :]
    extra_trips.loc[:, 'trip_id'] = extra_trips.loc[:, 'trip_id'] + ".trimmed"
    if 'block_id' in extra_trips.columns:
        extra_trips.loc[:, 'block_id'] = ""
    trips = pd.concat((trips, extra_trips))

    time_interval = options.end - options.begin
    start_time = pd.to_timedelta(time.strftime('%H:%M:%S', time.gmtime(options.begin)))

    # if time_interval >= 86400 (24 hs), no filter needed
    if time_interval < 86400 and options.end <= 86400:
        # if simulation time end on the same day
        end_time = pd.to_timedelta(time.strftime('%H:%M:%S', time.gmtime(options.end)))
        stop_times = stop_times[(start_time <= stop_times['departure_fixed']) &
                                (stop_times['departure_fixed'] <= end_time)]
    elif time_interval < 86400 and options.end > 86400:
        # if simulation time includes next day trips
        end_time = pd.to_timedelta(time.strftime('%H:%M:%S', time.gmtime(options.end - 86400)))
        stop_times = stop_times[~((stop_times['departure_fixed'] > end_time) &
                                  (stop_times['departure_fixed'] < start_time))]

    # filter trips for a representative date
    weekday = 'monday tuesday wednesday thursday friday saturday sunday'.split(
    )[datetime.datetime.strptime(options.date, "%Y%m%d").weekday()]
    removed = calendar_dates[(calendar_dates.date == options.date) &
                             (calendar_dates.exception_type == '2')]
    services = calendar[(calendar.start_date <= options.date) &
                        (calendar.end_date >= options.date) &
                        (calendar[weekday] == '1') &
                        (~calendar.service_id.isin(removed.service_id))]
    added = calendar_dates[(calendar_dates.date == options.date) &
                           (calendar_dates.exception_type == '1')]
    trips_on_day = trips[trips.service_id.isin(services.service_id) |
                         trips.service_id.isin(added.service_id)]

    # filter routes by modes
    # We need to address difference between `trolleybus` and `bus`, therefore we will split
    # the comma-separated options.modes string into a tuple of strings denoting particular modes
    split_modes = options.modes.split(',')
    filter_gtfs_modes = [key for key, value in GTFS2OSM_MODES.items()
                         if value in split_modes]
    routes = routes[routes['route_type'].isin(filter_gtfs_modes)]
    if routes.empty:
        print("Warning! No GTFS data found for the given modes %s." % options.modes)
    if trips_on_day.empty:
        print("Warning! No GTFS data found for the given date %s." % options.date)

    data = routes, trips_on_day, shapes, stops, stop_times
    return data + (veh_cats,) if include_vehicle_categories else data


@benchmark
def discover_direction(routes, trips, stop_times):
    """
    Sets the direction value if it is not present in the GTFS data to identify separate
    directions of the same PT line.
    """
    # create a direction_id identifier from the stop sequence
    enhancedStopTimes = pd.merge(stop_times, pd.merge(trips, routes, on='route_id', how='left'), on='trip_id')
    groupedStopTimes = enhancedStopTimes.groupby(["trip_id"], as_index=False).agg({'stop_id': ' '.join})
    groupedStopTimes['direction_id'] = groupedStopTimes['stop_id'].apply(sha256hash)
    # copy the direction_id back to the trips file / join the DataFrame
    return pd.merge(trips, groupedStopTimes[['trip_id', 'direction_id']], on='trip_id', how='left')


def get_bbox_filter(net, bbox=None):
    if bbox:
        west, south, east, north = bbox
        if west > east or south > north:
            return lambda lon, lat: [False] * len(lon)
        corners = [net.convertLonLat2XY(lon, lat) for lon, lat in
                   ((west, south), (west, north), (east, south), (east, north))]
        x, y = zip(*corners)
        xmin, xmax = min(x), max(x)
        ymin, ymax = min(y), max(y)
    else:
        (xmin, ymin), (xmax, ymax) = net.getBBoxXY()

    def bbox_filter(lon, lat):
        x, y = net.convertLonLat2XY(lon, lat)
        return (xmin <= x) & (x <= xmax) & (ymin <= y) & (y <= ymax)
    return bbox_filter


def filter_bbox(data, lon_col, lat_col, options):
    if data.empty:
        return data
    if hasattr(options, 'bboxFilter'):
        mask = options.bboxFilter(data[lon_col].to_numpy(), data[lat_col].to_numpy())
        return data[mask]
    if options.bbox:
        bbox = options.bbox
        if isinstance(bbox, str):
            bbox = [float(coord) for coord in bbox.split(",")]
        west, south, east, north = bbox
        return data[(south <= data[lat_col]) & (data[lat_col] <= north) &
                    (west <= data[lon_col]) & (data[lon_col] <= east)]
    return data


@benchmark
def filter_gtfs(options, routes, trips_on_day, shapes, stops, stop_times, veh_cats=None):
    """
    Filters the gtfs-data by the given bounding box.

    If using shapes, searches the main shapes of route. A main shape represents the
    trip that is most often taken in a given public transport route. Only the paths
    (also referred to as routes) and stops of trips with main shapes will be mapped.
    Trips with secondary shapes will be defined by the start and end edge belonging
    to the main shape (if they a part of the main shape).
    """
    stops['stop_lat'] = stops['stop_lat'].astype(float)
    stops['stop_lon'] = stops['stop_lon'].astype(float)

    if shapes is not None:
        shapes['shape_pt_lat'] = shapes['shape_pt_lat'].astype(float)
        shapes['shape_pt_lon'] = shapes['shape_pt_lon'].astype(float)
        shapes['shape_pt_sequence'] = shapes['shape_pt_sequence'].astype(float)

        shapes = filter_bbox(shapes, 'shape_pt_lon', 'shape_pt_lat', options)

    # merge gtfs data from stop_times / trips / routes / stops
    trips_routes = pd.merge(trips_on_day, routes, on='route_id', suffixes=('', '_route'))
    _resolve_override(trips_routes, 'vehicle_category_id', 'vehicle_category_id_route')
    stops_times_merged = pd.merge(stop_times, stops, on='stop_id')
    gtfs_data = pd.merge(trips_routes, stops_times_merged, on='trip_id', suffixes=('', '_stop'))
    _resolve_override(gtfs_data, 'vehicle_category_id', 'vehicle_category_id_stop')
    if 'vehicle_category_id' in gtfs_data.columns and veh_cats is not None and not veh_cats.empty:
        gtfs_data = pd.merge(gtfs_data, veh_cats, on='vehicle_category_id', how='left')
    normalize_vehicle_categories_df(gtfs_data)
    if shapes is None:
        gtfs_data['shape_id'] = gtfs_data['route_id'] + "_" + gtfs_data['direction_id']

    # filter relevant information
    keep_cols = ['route_id', 'shape_id', 'trip_id', 'stop_id',
                 'route_short_name', 'route_type', 'trip_headsign',
                 'direction_id', 'stop_name', 'stop_lat', 'stop_lon',
                 'stop_sequence', 'arrival_fixed', 'departure_fixed']
    keep_cols.extend(column for column in VEHICLE_CATEGORY_COLUMNS if column in gtfs_data)
    gtfs_data = gtfs_data[keep_cols]

    # filter data inside SUMO net by stop location and shape
    gtfs_data = filter_bbox(gtfs_data, 'stop_lon', 'stop_lat', options)

    # get list of trips with departure time to allow a sorted output
    trip_list = gtfs_data.loc[gtfs_data.groupby('trip_id').stop_sequence.idxmin()]

    # add new column for unambiguous stop_id and edge in sumo
    gtfs_data["stop_item_id"] = None
    gtfs_data["edge_id"] = None
    # create dict with shapes and their main shape
    shapes_dict = {}

    if shapes is not None:
        # search main and secondary shapes for each pt line (route and direction)
        filtered_stops = gtfs_data.groupby(['route_id', 'direction_id', 'shape_id'])[
            "shape_id"].size().reset_index(name='counts')
        group_shapes = filtered_stops.groupby(['route_id', 'direction_id']).shape_id.aggregate(set).reset_index()

        filtered_stops = filtered_stops.loc[filtered_stops.groupby(['route_id', 'direction_id'])['counts'].idxmax()][[  # noqa
                                            'route_id', 'shape_id', 'direction_id']]
        filtered_stops = pd.merge(filtered_stops, group_shapes, on=['route_id', 'direction_id'])

        for row in filtered_stops.itertuples():
            for sec_shape in row.shape_id_y:
                shapes_dict[sec_shape] = row.shape_id_x

        # create data frame with main shape for stop location
        filtered_stops = gtfs_data[gtfs_data['shape_id'].isin(filtered_stops.shape_id_x)]
        filtered_stops = filtered_stops[['route_id', 'shape_id', 'stop_id',
                                        'route_short_name', 'route_type',
                                         'trip_headsign', 'direction_id',
                                         'stop_name', 'stop_lat', 'stop_lon']].drop_duplicates()
    else:
        # If not using shapes, searches for the most common sequence of stops in a route.
        # Only the paths and stops of these main sequences are mapped. Creates 'shapes' with
        # the coordinates of first and last stop in main route sequences, used for mapping later.

        # create a new stop id with their trip sequence
        gtfs_data['new_stop_id'] = gtfs_data['stop_sequence'].astype(str) + '_' + gtfs_data['stop_id']

        # for a given trip, put the stops into a list and then into a string
        group_stops = gtfs_data.groupby(['trip_id', 'shape_id']).new_stop_id.aggregate(list).reset_index()
        group_stops['new_stop_id'] = group_stops['new_stop_id'].str.join(' ')

        # for a given shape (route and direction),
        # count the number of times the particular stop sequence (sequence and stop_id) is used
        group_size = group_stops.groupby(['shape_id', 'new_stop_id']).new_stop_id.size().reset_index(name='counts')

        # get one main route (most common sequence of stops) for each shape
        group_routes = group_size.loc[group_size.groupby(['shape_id']).counts.idxmax()]

        # split string of stops into list again
        group_routes['new_stop_id'] = group_routes['new_stop_id'].str.split(' ')

        # get all stops in all the main routes
        routes_stops = group_routes.explode('new_stop_id', ignore_index=True)
        routes_stops[['stop_sequence', 'stop_id']] = routes_stops.new_stop_id.str.split('_', expand=True)
        routes_stops['stop_sequence'] = routes_stops['stop_sequence'].astype(float)

        stop_indexes = []
        # loop through all unique shapes and collect the first and last stop in sequence
        for shape in routes_stops['shape_id'].unique():
            first_stop_index = routes_stops.loc[routes_stops['shape_id'] == shape, 'stop_sequence'].idxmin()
            last_stop_index = routes_stops.loc[routes_stops['shape_id'] == shape, 'stop_sequence'].idxmax()
            stop_indexes.append(first_stop_index)
            stop_indexes.append(last_stop_index)

        # drop indexes that have duplicates (i.e. first and last stop are the same)
        end_stops_index = [x for x in stop_indexes if stop_indexes.count(x) == 1]

        # create new 'shapes' file with the coordinates of first and last stop
        stop_info = gtfs_data[['shape_id', 'stop_id', 'stop_lat', 'stop_lon']].drop_duplicates()
        stop_shape = routes_stops.loc[end_stops_index, ['shape_id', 'stop_id', 'stop_sequence']]
        shapes = pd.merge(stop_shape, stop_info, on=['shape_id', 'stop_id'])
        shapes = shapes.rename(columns={"stop_sequence": "shape_pt_sequence",
                               "stop_lon": "shape_pt_lon", "stop_lat": "shape_pt_lat"})

        # all stops of main routes, dropped routes with only 1 stop
        routes_stops = routes_stops.loc[routes_stops['shape_id'].isin(shapes['shape_id'])]

        # shapes dictionary is just the shape id in both columns
        for shape in shapes['shape_id'].unique():
            shapes_dict[shape] = shape

        # all stops of main routes, with other infos.
        # stop_sequence is used in merge because some stops are repeated twice in a route
        filtered_stops = pd.merge(routes_stops, gtfs_data,
                                  on=['shape_id', 'stop_id', 'stop_sequence'],
                                  how='left')[['route_id', 'stop_id', 'shape_id',
                                               'route_short_name', 'route_type', 'trip_headsign', 'direction_id',
                                               'stop_name', 'stop_lat', 'stop_lon', 'stop_sequence']
                                              ].drop_duplicates(['shape_id', 'stop_id', 'stop_sequence'])

    return gtfs_data, trip_list, filtered_stops, shapes, shapes_dict


def write_vtypes(options, seen=None):
    if options.vtype_output:
        with sumolib.openz(options.vtype_output, mode='w') as vout:
            sumolib.xml.writeHeader(vout, root="additional", options=options)
            if isinstance(seen, dict):
                for vtype_id, (sumo_class, cap, cat_name) in sorted(seen.items()):
                    cap_attr = ' personCapacity="%s"' % cap if cap else ''
                    if cat_name:
                        vout.write(u'    <vType id="%s" vClass="%s"%s>\n' % (vtype_id, sumo_class, cap_attr))
                        vout.write(u'        <param key="gtfs.vehicle_category_name" value=%s/>\n' %
                                   sumolib.xml.quoteattr(str(cat_name), True))
                        vout.write(u'    </vType>\n')
                    else:
                        vout.write(u'    <vType id="%s" vClass="%s"%s/>\n' % (vtype_id, sumo_class, cap_attr))
            else:
                for osm_type, sumo_class in sorted(OSM2SUMO_MODES.items()):
                    if osm_type in options.modes and (seen is None or osm_type in seen):
                        vout.write(u'    <vType id="%s" vClass="%s"/>\n' %
                                   (osm_type, sumo_class))
            vout.write(u'</additional>\n')


def time2sec(s):
    t = s.split(":")
    return int(t[0]) * 3600 + int(t[1]) * 60 + int(t[2])


def joinBlocks(data):
    """For trips that have the same non-empty block_id:
       - sort trips by first depart
       - swap trip_id and block_id (old trip_id can be written as stop attribute tripId)
       - concatenate route_ids to form a descriptive route id for the joined trips
       - renumber stop_sequence
    """
    blocks = []
    for block_id, block in data.groupby('block_id', dropna=False):
        if not pd.isna(block_id) and block_id != "":
            departs = block.groupby('trip_id')['departure_time'].min().rename('trip_departure_time')
            if len(departs) > 1:
                block = block.join(departs, on='trip_id')
                block.sort_values(by=['trip_departure_time', 'stop_sequence'], inplace=True)
                block.reset_index(drop=True, inplace=True)
                block['stop_sequence'] = block.index
                # block.to_csv('debug_%s.csv' % block_id, sep=";", index=False)
                del block['trip_departure_time']
                # swap columns so later code will treat the block like a single trip (but preserve the original trip_id)
                block[['trip_id', 'block_id']] = block[['block_id', 'trip_id']].values
                # concatenate route_ids if they differ within the block
                block['route_id'] = "_".join(block['route_id'].unique())
        blocks.append(block)
    return pd.concat(blocks)


def get_merged_data(options, idOrigins=None):
    feeds = readMergedFeeds(options)
    mappings = getFeedIDMaps([(frame,) for frame in feeds], MERGED_ID_COLUMNS,
                             getJoinedBlockIDs(feeds, options.joinBlocks))
    if idOrigins is not None:
        idOrigins.update(getFeedIDOrigins(mappings))
    for frame, mapping in zip(feeds, mappings):
        applyFeedIDMap(frame, mapping)
    merged = concatFeeds(feeds)
    if "block_id" not in merged:
        options.joinBlocks = False
    return merged


def readMergedFeeds(options):
    return [_get_merged_feed(options, filename) for filename in options.gtfs.split(',')]


def _get_merged_feed(options, filename):
    with sumolib.openz(filename, mode="rb", tryGZip=False, printErrors=True) as stream:
        with zipfile.ZipFile(stream) as gtfsZip:
            routes, trips_on_day, _, stops, stop_times, veh_cats = import_gtfs(
                options, gtfsZip, include_vehicle_categories=True, filename=filename)
            zones = None
            if "fare_stops.txt" in gtfsZip.namelist():
                zones = pd.read_csv(gtfsZip.open("fare_stops.txt"), dtype=str)

    if options.bbox or hasattr(options, 'bboxFilter'):
        stops['stop_lat'] = stops['stop_lat'].astype(float)
        stops['stop_lon'] = stops['stop_lon'].astype(float)
        stops = filter_bbox(stops, 'stop_lon', 'stop_lat', options)
    stop_times['arrival_time'] = stop_times['arrival_time'].map(time2sec)
    stop_times['departure_time'] = stop_times['departure_time'].map(time2sec)

    if zones is not None:
        stops_merged = pd.merge(pd.merge(stops, stop_times, on='stop_id'), zones, on='stop_id')
    else:
        stops_merged = pd.merge(stops, stop_times, on='stop_id')
        stops_merged['fare_zone'] = ''
        stops_merged['fare_token'] = ''
        stops_merged['start_char'] = ''

    trips_routes_merged = pd.merge(trips_on_day, routes, on='route_id', suffixes=('', '_route'))
    _resolve_override(trips_routes_merged, 'vehicle_category_id', 'vehicle_category_id_route')
    merged = pd.merge(stops_merged, trips_routes_merged, on='trip_id', suffixes=('_stop', '')).drop_duplicates()
    _resolve_override(merged, 'vehicle_category_id', 'vehicle_category_id_stop')
    if 'vehicle_category_id' in merged.columns and veh_cats is not None and not veh_cats.empty:
        merged = pd.merge(merged, veh_cats, on='vehicle_category_id', how='left')
    normalize_vehicle_categories_df(merged)
    cols = ['trip_id', 'block_id', 'route_id', 'route_short_name', 'route_type',
            'stop_id', 'stop_name', 'stop_lat', 'stop_lon', 'stop_sequence',
            'fare_zone', 'fare_token', 'start_char', 'trip_headsign',
            'arrival_time', 'departure_time']
    # 'block_id' is optional
    if 'block_id' not in merged.columns:
        cols.remove('block_id')
    for column in VEHICLE_CATEGORY_COLUMNS:
        if column in merged.columns and (merged[column] != "").any():
            cols.append(column)
    return merged[cols]


def getBestLane(net, lon, lat, radius, stop_length, center, edge_set, pt_class, last_pos=None):
    # get edges near stop location
    x, y = net.convertLonLat2XY(lon, lat)
    edges = [e for e in net.getNeighboringEdges(x, y, radius, includeJunctions=False) if e[0].getID() in edge_set]
    # sort by distance but have edges longer than stop length first
    # TODO we should rather go for maximum overlap but it is unclear how to weight this against distance
    for edge, _ in sorted(edges, key=lambda x: (x[0].getLength() <= stop_length, x[1])):
        for lane in edge.getLanes():
            if lane.allows(pt_class):
                pos = lane.getClosestLanePosAndDist((x, y))[0]
                start = max(0, pos - (stop_length / 2. if center else stop_length))
                end = min(start + stop_length, lane.getLength())
                if last_pos is None or end >= last_pos[1] or edge.getID() != last_pos[0]:
                    return lane.getID(), start, end
    return None


def getAccess(net, lon, lat, radius, lane_id, max_access=10):
    x, y = net.convertLonLat2XY(lon, lat)
    lane = net.getLane(lane_id)
    access = []
    if not lane.getEdge().allows("pedestrian"):
        for access_edge, _ in sorted(net.getNeighboringEdges(x, y, radius), key=lambda i: (i[1], i[0].getID())):
            if access_edge.allows("pedestrian"):
                access_lane_idx, access_pos, access_dist = access_edge.getClosestLanePosDist((x, y))
                if not access_edge.getLane(access_lane_idx).allows("pedestrian"):
                    for idx, lane in enumerate(access_edge.getLanes()):
                        if lane.allows("pedestrian"):
                            access_lane_idx = idx
                            break
                access.append((u'        <access friendlyPos="true" lane="%s_%s" pos="%.2f" length="%.2f"/>\n') %
                              (access_edge.getID(), access_lane_idx, access_pos, 1.5 * access_dist))
                if len(access) == max_access:
                    break
    return access


def loadGTFS(options, idOrigins=None):
    if options.mergedCSV:
        # Need everything except few columns as strings. The exceptions are:
        # - `arrival_time` and `departure_time` have to be integers,
        # - `stop_lat`, `stop_lon`, and `stop_sequence` have to be floats
        full_data_merged = pd.read_csv(options.mergedCSV, sep=";",
                                       keep_default_na=False,
                                       dtype=str)
        full_data_merged['arrival_time'] = full_data_merged['arrival_time'].astype(int)
        full_data_merged['departure_time'] = full_data_merged['departure_time'].astype(int)
        full_data_merged['stop_lat'] = full_data_merged['stop_lat'].astype(float)
        full_data_merged['stop_lon'] = full_data_merged['stop_lon'].astype(float)
        full_data_merged['stop_sequence'] = full_data_merged['stop_sequence'].astype(float)
        if 'block_id' not in full_data_merged.columns:
            options.joinBlocks = False
        normalize_vehicle_categories_df(full_data_merged)
    else:
        full_data_merged = get_merged_data(options, idOrigins)
    if options.joinBlocks and not full_data_merged.empty:
        full_data_merged = joinBlocks(full_data_merged)
    if options.coupling == "remove" and not full_data_merged.empty:
        full_data_merged = coupling.remove_coupled(full_data_merged)
    if options.mergedCSVOutput:
        full_data_merged.sort_values(by=['trip_id', 'stop_sequence'], inplace=True)
        full_data_merged.to_csv(options.mergedCSVOutput, sep=";", index=False)

    return full_data_merged
