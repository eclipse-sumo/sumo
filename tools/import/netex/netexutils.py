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

# @file    netexutils.py
# @author  Eclipse SUMO contributors
# @date    2026-12-14

"""
NeTEx (CEN/TS 16614) parser and dialect handlers for netex2pt.py
"""

from __future__ import print_function
from __future__ import absolute_import

import datetime
import io
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict

import pandas as pd

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools", "import", "gtfs"))
import sumolib  # noqa
import gtfsutils  # noqa
from gtfsutils import GTFS2OSM_MODES  # noqa


XSI_LOCATION = "{http://www.w3.org/2001/XMLSchema-instance}schemaLocation"
MAX_SCHEMA_ERRORS = 5
SUPPORTED_DIALECTS = ("CEN", "NL", "NORD", "FR")

DIALECT_PROFILES = {
    "CEN": {
        "default_crs": "EPSG:4326",
        "prefer_dated_journeys": False,
        "prefer_availability_conditions": False,
        "description": "Generic CEN NeTEx / EPIP",
    },
    "NL": {
        "default_crs": "EPSG:28992",
        "prefer_dated_journeys": False,
        "prefer_availability_conditions": True,
        "description": "Dutch BISON NeTEx-NL",
    },
    "NORD": {
        "default_crs": "EPSG:4326",
        "prefer_dated_journeys": True,
        "prefer_availability_conditions": False,
        "description": "Nordic NeTEx Profile (Entur)",
    },
    "FR": {
        "default_crs": "EPSG:4326",
        "prefer_dated_journeys": False,
        "prefer_availability_conditions": False,
        "description": "French NeTEx Profile (Profil France)",
    },
}

NETEX_MODE_TO_GTFS = {
    "bus": "3",
    "coach": "3",
    "trolleybus": "11",
    "tram": "0",
    "metro": "1",
    "underground": "1",
    "urbanrail": "108",
    "lightrail": "108",
    "monorail": "12",
    "rail": "2",
    "water": "4",
    "ferry": "4",
    "cableway": "6",
    "telecabin": "6",
    "gondola": "6",
    "chairlift": "6",
    "funicular": "7",
    "air": "1100",
    "taxi": "1500",
}

NETEX_SUBMODE_TO_GTFS = {
    "suburbanrailway": "109",
    "urbanrailway": "1",
    "metro": "1",
    "tube": "1",
    "citytram": "0",
    "localtram": "0",
    "regionaltram": "0",
    "sightseeingtram": "0",
    "tramtrain": "0",
    "lightrail": "108",
    "localbus": "3",
    "regionalbus": "3",
    "expressbus": "3",
    "nightbus": "3",
    "schoolbus": "3",
    "shuttlebus": "3",
    "demandandresponsebus": "3",
    "nationalcoach": "3",
    "internationalcoach": "3",
    "regionalcoach": "3",
    "localpassengerferry": "4",
    "regionalpassengerferry": "4",
    "internationalpassengerferry": "4",
    "localcarferry": "4",
    "internationalcarferry": "4",
    "highspeedpassengerservice": "4",
    "funicular": "7",
    "telecabin": "6",
    "cablecar": "6",
}

WEEKDAY_TOKENS = {
    "monday": {0},
    "tuesday": {1},
    "wednesday": {2},
    "thursday": {3},
    "friday": {4},
    "saturday": {5},
    "sunday": {6},
    "weekdays": {0, 1, 2, 3, 4},
    "weekend": {5, 6},
    "everyday": {0, 1, 2, 3, 4, 5, 6},
    "none": set(),
}

_TRANSFORMER_CACHE = {}


def local_name(tag):
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _child(elem, name):
    for ch in elem:
        if local_name(ch.tag) == name:
            return ch
    return None


def _children(elem, name):
    return [ch for ch in elem if local_name(ch.tag) == name]


def _child_text(elem, name):
    ch = _child(elem, name)
    if ch is not None and ch.text is not None:
        return ch.text.strip()
    return ""


def _child_ref(elem, *names):
    for name in names:
        ch = _child(elem, name)
        if ch is not None:
            ref = (ch.get("ref") or "").strip()
            if ref:
                return ref
    return ""


def _parse_bool(val, default=True):
    if val is None or val == "":
        return default
    low = str(val).strip().lower()
    if low in ("true", "1", "yes"):
        return True
    if low in ("false", "0", "no"):
        return False
    return default


def _parse_int(val, default=None):
    if val is None or val == "":
        return default
    try:
        return int(str(val).strip())
    except ValueError:
        return default


def parse_target_date(date_str):
    if not date_str:
        return None
    cleaned = str(date_str).strip()
    for fmt in ("%Y%m%d", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(cleaned, fmt).date()
        except ValueError:
            pass
    raise ValueError("Invalid --date '%s'. Expected format 'YYYYMMDD' or 'YYYY-MM-DD'." % date_str)


def _parse_iso_date(val):
    if not val:
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", val.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _parse_clock_time(val):
    if not val:
        return None
    m = re.match(r"^(\d{1,2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?$", val.strip())
    if not m:
        return None
    hours = int(m.group(1))
    minutes = int(m.group(2))
    seconds = int(m.group(3)) if m.group(3) is not None else 0
    return hours * 3600 + minutes * 60 + seconds


def _parse_iso_duration(val):
    if not val:
        return 0
    m = re.match(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?$", val.strip())
    if not m:
        return 0
    days = int(m.group(1) or 0)
    hours = int(m.group(2) or 0)
    minutes = int(m.group(3) or 0)
    seconds = int(round(float(m.group(4) or 0)))
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def rd_to_wgs84(x, y):
    """Convert Dutch RD New (EPSG:28992) coordinates to WGS84 (lon, lat).

    Uses the official Schreutelkamp & Strang van Hees (2001) polynomial
    approximation as a dependency-free fallback when pyproj is unavailable.
    """
    dx = (x - 155000.0) * 1e-5
    dy = (y - 463000.0) * 1e-5
    sum_n = (
        3235.65389 * dy
        - 32.58297 * dx * dx
        - 0.24750 * dy * dy
        - 0.84978 * dx * dx * dy
        - 0.06550 * dy * dy * dy
        - 0.01709 * dx * dx * dy * dy
        - 0.00738 * dx
        + 0.00530 * dx * dx * dx * dx
        - 0.00039 * dx * dx * dy * dy * dy
        + 0.00033 * dx * dx * dx * dx * dy
        - 0.00012 * dx * dy
    )
    sum_e = (
        5260.52916 * dx
        + 105.94684 * dx * dy
        + 2.45656 * dx * dy * dy
        - 0.81885 * dx * dx * dx
        + 0.05594 * dx * dy * dy * dy
        - 0.05607 * dx * dx * dx * dy
        + 0.01199 * dy
        - 0.00256 * dx * dx * dx * dy * dy
        + 0.00128 * dx * dy * dy * dy * dy
        + 0.00022 * dy * dy
        - 0.00022 * dx * dx
        + 0.00026 * dx * dx * dx * dx * dx
    )
    lat = 52.15517440 + sum_n / 3600.0
    lon = 5.38720621 + sum_e / 3600.0
    return lon, lat


def _transform_epsg_to_wgs84(epsg_code, x, y):
    key = int(epsg_code)
    if key not in _TRANSFORMER_CACHE:
        try:
            import pyproj
            _TRANSFORMER_CACHE[key] = pyproj.Transformer.from_crs(
                "EPSG:%d" % key, "EPSG:4326", always_xy=True
            )
        except ImportError:
            _TRANSFORMER_CACHE[key] = None
    transformer = _TRANSFORMER_CACHE[key]
    if transformer is not None:
        lon, lat = transformer.transform(x, y)
        return float(lon), float(lat)
    if key == 28992:
        return rd_to_wgs84(x, y)
    raise RuntimeError(
        "Coordinate conversion from EPSG:%d requires pyproj; install pyproj or provide WGS84 coordinates." % key
    )


def _convert_pos_to_lonlat(v0, v1, srs_name, dialect):
    srs = (srs_name or "").strip()
    if not srs and dialect:
        srs = DIALECT_PROFILES.get(dialect, {}).get("default_crs", "EPSG:4326")
    srs_upper = srs.upper()

    epsg_match = re.search(r"EPSG:+(\d+)", srs_upper) or re.search(r"EPSG/\d+/(\d+)", srs_upper)
    epsg_code = int(epsg_match.group(1)) if epsg_match else None

    if epsg_code is None:
        if "CRS84" in srs_upper or "CRS:84" in srs_upper or "WGS84" in srs_upper or "WGS 84" in srs_upper:
            return float(v0), float(v1)
        if abs(v0) > 180.0 or abs(v1) > 180.0:
            if dialect == "NL":
                epsg_code = 28992
            elif dialect == "FR":
                epsg_code = 2154
            else:
                epsg_code = 28992

    if epsg_code == 4326 or epsg_code is None:
        if abs(v0) > 180.0 or abs(v1) > 180.0:
            if dialect == "FR":
                return _transform_epsg_to_wgs84(2154, v0, v1)
            if dialect == "NL":
                return _transform_epsg_to_wgs84(28992, v0, v1)
        if abs(v0) > 90.0 and abs(v1) <= 90.0:
            return float(v0), float(v1)
        if "URN:OGC:DEF:CRS:" in srs_upper or "OPENGIS.NET/DEF/CRS/" in srs_upper or epsg_code == 4326:
            return float(v1), float(v0)
        return float(v0), float(v1)

    return _transform_epsg_to_wgs84(epsg_code, v0, v1)


def _extract_location(elem, default_srs, dialect):
    """Extract (lon, lat) in WGS84 from an element containing Centroid or Location."""
    if elem is None:
        return None
    centroid = _child(elem, "Centroid")
    loc = _child(centroid, "Location") if centroid is not None else _child(elem, "Location")
    if loc is None and local_name(elem.tag) == "Location":
        loc = elem
    if loc is None:
        loc = centroid
    if loc is None:
        return None

    lon_txt = _child_text(loc, "Longitude")
    lat_txt = _child_text(loc, "Latitude")
    if lon_txt and lat_txt:
        try:
            return float(lon_txt), float(lat_txt)
        except ValueError:
            return None

    pos_elem = _child(loc, "pos")
    point_elem = _child(loc, "Point")
    if pos_elem is None and point_elem is not None:
        pos_elem = _child(point_elem, "pos")
    if pos_elem is not None and pos_elem.text:
        parts = pos_elem.text.strip().split()
        if len(parts) >= 2:
            try:
                v0, v1 = float(parts[0]), float(parts[1])
            except ValueError:
                return None
            srs = (
                pos_elem.get("srsName")
                or (point_elem.get("srsName") if point_elem is not None else None)
                or loc.get("srsName")
                or default_srs
            )
            return _convert_pos_to_lonlat(v0, v1, srs, dialect)
    return None


def _extract_submode(elem):
    sub_elem = _child(elem, "TransportSubmode")
    if sub_elem is None:
        return ""
    for ch in sub_elem:
        if ch.text and ch.text.strip():
            return ch.text.strip()
    return (sub_elem.text or "").strip()


def resolve_route_type(transport_mode, transport_submode=""):
    sub_key = re.sub(r"[^a-z]", "", (transport_submode or "").lower())
    if sub_key in NETEX_SUBMODE_TO_GTFS:
        return NETEX_SUBMODE_TO_GTFS[sub_key]
    mode_key = re.sub(r"[^a-z]", "", (transport_mode or "").lower())
    if mode_key in NETEX_MODE_TO_GTFS:
        return NETEX_MODE_TO_GTFS[mode_key]
    return "3"


def iter_netex_sources(netex_spec):
    """Resolve --netex into an ordered list of (label, xml_bytes, base_dir) entries.

    Supports single XML files, .xml.gz files, .zip archives with multiple XML
    members, directories of XML files, and comma-separated path lists.
    """
    if not netex_spec:
        raise ValueError("Option --netex must specify at least one file, archive, or directory.")
    raw_entries = [p.strip() for p in str(netex_spec).split(",") if p.strip()]
    sources = []
    for entry in raw_entries:
        if not os.path.exists(entry):
            raise FileNotFoundError("NeTEx input path '%s' does not exist." % entry)
        if os.path.isdir(entry):
            found = []
            for root_dir, dirs, fnames in os.walk(entry):
                dirs.sort()
                for fn in sorted(fnames):
                    if fn.startswith("."):
                        continue
                    low = fn.lower()
                    if low.endswith((".xml", ".xml.gz")):
                        found.append(os.path.join(root_dir, fn))
            for fp in found:
                with sumolib.openz(fp, mode="rb", tryGZip=True) as fh:
                    sources.append((fp, fh.read(), os.path.dirname(os.path.abspath(fp))))
        elif zipfile.is_zipfile(entry):
            base_dir = os.path.dirname(os.path.abspath(entry))
            with zipfile.ZipFile(entry, "r") as zf:
                members = sorted(
                    m for m in zf.namelist()
                    if not m.endswith("/")
                    and not m.startswith("__MACOSX/")
                    and not os.path.basename(m).startswith(".")
                    and m.lower().endswith(".xml")
                )
                for member in members:
                    sources.append(("%s:%s" % (entry, member), zf.read(member), base_dir))
        else:
            with sumolib.openz(entry, mode="rb", tryGZip=True) as fh:
                sources.append((entry, fh.read(), os.path.dirname(os.path.abspath(entry))))
    if not sources:
        raise ValueError("No NeTEx XML files found in '%s'." % netex_spec)
    return sources


def _local_schema_location(xml_bytes, base_dir):
    try:
        for _, elem in ET.iterparse(io.BytesIO(xml_bytes), events=("start",)):
            ns = elem.tag.partition("}")[0].lstrip("{") if "}" in elem.tag else None
            parts = elem.get(XSI_LOCATION, "").split()
            for i in range(0, len(parts) - 1, 2):
                if parts[i] == ns or ns is None:
                    loc = parts[i + 1]
                    if re.match(r"^https?://", loc):
                        return None
                    cand = loc if os.path.isabs(loc) else os.path.join(base_dir, loc)
                    if os.path.isfile(cand):
                        return cand
            return None
    except ET.ParseError:
        return None


def validate_netex_sources(sources, schema=None, no_validate=False, verbose=False):
    """Optionally validate NeTEx XML inputs against a local XSD schema when lxml is available."""
    if no_validate:
        return
    if schema and not os.path.isfile(schema):
        raise FileNotFoundError("NeTEx schema file '%s' does not exist." % schema)

    candidate_locations = {}
    for label, xml_bytes, base_dir in sources:
        loc = schema or _local_schema_location(xml_bytes, base_dir)
        if loc is not None:
            candidate_locations[label] = loc

    if not candidate_locations:
        if verbose:
            print("Skipping XSD validation because no local schema was specified.")
        return

    try:
        from lxml import etree
    except ImportError:
        if schema:
            print("Warning: Skipping NeTEx schema validation because lxml is not installed.", file=sys.stderr)
        elif verbose:
            print("Skipping XSD validation because lxml is not installed.")
        return

    compiled = {}
    for label, xml_bytes, _ in sources:
        loc = candidate_locations.get(label)
        if loc is None:
            continue
        try:
            if loc not in compiled:
                compiled[loc] = etree.XMLSchema(etree.parse(loc))
            xsd = compiled[loc]
            doc = etree.parse(io.BytesIO(xml_bytes))
            valid = xsd.validate(doc)
        except (OSError, ValueError, etree.LxmlError) as exc:
            if schema or verbose:
                print("Warning: Skipping schema validation of '%s' (%s)." % (label, exc), file=sys.stderr)
            continue
        if not valid:
            errors = list(xsd.error_log)
            print("Warning: '%s' does not conform to schema '%s' (%s error(s), use --no-validate to disable):" % (
                label, os.path.basename(loc), len(errors)), file=sys.stderr)
            for err in errors[:MAX_SCHEMA_ERRORS]:
                print("  line %s: %s" % (err.line, err.message), file=sys.stderr)
            if len(errors) > MAX_SCHEMA_ERRORS:
                print("  ... and %s more" % (len(errors) - MAX_SCHEMA_ERRORS), file=sys.stderr)


class NeTExData(object):
    """Unified in-memory representation of parsed NeTEx frames across one or more XML files."""

    def __init__(self):
        self.root_versions = []
        self.participant_refs = []
        self.type_of_frame_refs = []
        self.default_location_systems = []
        self.codespaces = []
        self.id_prefixes = set()

        self.stop_places = {}
        self.quays = {}
        self.scheduled_stop_points = {}
        self.stop_assignments = {}

        self.lines = {}
        self.routes = {}
        self.destination_displays = {}
        self.journey_patterns = {}
        self.spijp_to_info = {}

        self.vehicle_types = {}
        self.journey_to_block = {}

        self.service_calendars = []
        self.day_types = {}
        self.operating_days = {}
        self.operating_periods = {}
        self.day_type_assignments = []
        self.availability_conditions = {}
        self.dated_service_journeys = []
        self.dsj_by_sj = defaultdict(list)

        self.service_journeys = []

    def record_id_prefix(self, obj_id):
        if obj_id and ":" in obj_id:
            self.id_prefixes.add(obj_id.split(":", 1)[0].upper())


def detect_dialect(data):
    """Auto-detect NeTEx national profile (NL, NORD, FR) or generic CEN."""
    joined_meta = " ".join(
        data.root_versions
        + data.participant_refs
        + data.type_of_frame_refs
        + data.default_location_systems
        + data.codespaces
    ).upper()

    if "BISON" in joined_meta or "NETEX-NL" in joined_meta or "28992" in joined_meta or "NL" in data.id_prefixes:
        return "NL"
    if (
        "FR-NETEX" in joined_meta
        or "NETEX_ARRET" in joined_meta
        or "NETEX_HORAIRES" in joined_meta
        or "NETEX_LIGNE" in joined_meta
        or "2154" in joined_meta
        or "FR" in data.id_prefixes
    ):
        return "FR"
    if (
        "ENTUR" in joined_meta
        or "NORDIC" in joined_meta
        or bool(data.dated_service_journeys)
        or bool(data.id_prefixes & {"NO", "NSR", "SE", "DK", "FI", "NP", "RUT", "VY", "ATB"})
    ):
        return "NORD"
    return "CEN"


def _parse_availability_condition(elem):
    cond_id = (elem.get("id") or "").strip()
    from_date = _parse_iso_date(_child_text(elem, "FromDate"))
    to_date = _parse_iso_date(_child_text(elem, "ToDate"))
    bits = _child_text(elem, "ValidDayBits").replace(" ", "")
    is_avail_txt = _child_text(elem, "IsAvailable") or _child_text(elem, "isAvailable")
    is_available = _parse_bool(is_avail_txt, default=True)

    dt_refs = []
    dt_container = _child(elem, "dayTypes")
    if dt_container is not None:
        for ch in _children(dt_container, "DayTypeRef"):
            ref = (ch.get("ref") or "").strip()
            if ref:
                dt_refs.append(ref)
    for ch in _children(elem, "DayTypeRef"):
        ref = (ch.get("ref") or "").strip()
        if ref and ref not in dt_refs:
            dt_refs.append(ref)

    return {
        "id": cond_id,
        "from_date": from_date,
        "to_date": to_date,
        "valid_day_bits": bits or None,
        "is_available": is_available,
        "day_type_refs": dt_refs,
    }


def _collect_validity_conditions(elem, data):
    """Extract inline AvailabilityConditions and AvailabilityConditionRefs from an element."""
    inline_conds = []
    cond_refs = []
    for container_name in ("validityConditions", "contentValidityConditions", "availabilityConditions"):
        vc = _child(elem, container_name)
        if vc is None:
            continue
        for ch in vc:
            tag = local_name(ch.tag)
            if tag == "AvailabilityCondition":
                parsed = _parse_availability_condition(ch)
                inline_conds.append(parsed)
                if parsed["id"]:
                    data.availability_conditions[parsed["id"]] = parsed
            elif tag == "AvailabilityConditionRef":
                ref = (ch.get("ref") or "").strip()
                if ref:
                    cond_refs.append(ref)
    return inline_conds, cond_refs


def _parse_frame_defaults(frame_elem, inherited_srs, data):
    srs = inherited_srs
    defaults = _child(frame_elem, "FrameDefaults")
    if defaults is not None:
        loc_sys = _child_text(defaults, "DefaultLocationSystem")
        if loc_sys:
            srs = loc_sys
            data.default_location_systems.append(loc_sys)
    return srs


def _parse_stop_place(elem, default_srs, dialect, data):
    sp_id = (elem.get("id") or "").strip()
    if not sp_id:
        return
    data.record_id_prefix(sp_id)
    loc = _extract_location(elem, default_srs, dialect)
    tz_ref = _child_ref(elem, "TariffZoneRef")
    if not tz_ref:
        tzs = _child(elem, "tariffZones")
        if tzs is not None:
            tz_ref = _child_ref(tzs, "TariffZoneRef")
    data.stop_places[sp_id] = {
        "id": sp_id,
        "name": _child_text(elem, "Name") or _child_text(elem, "ShortName"),
        "lon": loc[0] if loc else None,
        "lat": loc[1] if loc else None,
        "transport_mode": _child_text(elem, "TransportMode"),
        "tariff_zone": tz_ref,
    }
    quays_elem = _child(elem, "quays")
    if quays_elem is not None:
        for q in _children(quays_elem, "Quay"):
            _parse_quay(q, default_srs, dialect, data, stop_place_id=sp_id)


def _parse_quay(elem, default_srs, dialect, data, stop_place_id=""):
    q_id = (elem.get("id") or "").strip()
    if not q_id:
        return
    data.record_id_prefix(q_id)
    loc = _extract_location(elem, default_srs, dialect)
    tz_ref = _child_ref(elem, "TariffZoneRef")
    data.quays[q_id] = {
        "id": q_id,
        "name": _child_text(elem, "Name") or _child_text(elem, "ShortName"),
        "public_code": _child_text(elem, "PublicCode"),
        "lon": loc[0] if loc else None,
        "lat": loc[1] if loc else None,
        "stop_place_id": stop_place_id,
        "tariff_zone": tz_ref,
    }


def _parse_scheduled_stop_point(elem, default_srs, dialect, data):
    ssp_id = (elem.get("id") or "").strip()
    if not ssp_id:
        return
    data.record_id_prefix(ssp_id)
    loc = _extract_location(elem, default_srs, dialect)
    user_stop_code = ""
    pc = _child(elem, "PrivateCode")
    if pc is not None and pc.text:
        user_stop_code = pc.text.strip()
    pcs = _child(elem, "privateCodes")
    if pcs is not None:
        for ch in _children(pcs, "PrivateCode"):
            if ch.text and ch.text.strip():
                if (ch.get("type") or "").lower() == "userstopcode" or not user_stop_code:
                    user_stop_code = ch.text.strip()
    tz_ref = _child_ref(elem, "TariffZoneRef")
    if not tz_ref:
        tzs = _child(elem, "tariffZones")
        if tzs is not None:
            tz_ref = _child_ref(tzs, "TariffZoneRef")
    data.scheduled_stop_points[ssp_id] = {
        "id": ssp_id,
        "name": _child_text(elem, "Name") or _child_text(elem, "ShortName"),
        "lon": loc[0] if loc else None,
        "lat": loc[1] if loc else None,
        "user_stop_code": user_stop_code,
        "stop_place_ref": _child_ref(elem, "StopPlaceRef"),
        "quay_ref": _child_ref(elem, "QuayRef"),
        "tariff_zone": tz_ref,
    }


def _parse_passenger_stop_assignment(elem, data):
    ssp_ref = _child_ref(elem, "ScheduledStopPointRef")
    if not ssp_ref:
        return
    quay_ref = _child_ref(elem, "QuayRef")
    sp_ref = _child_ref(elem, "StopPlaceRef")
    order = _parse_int(elem.get("order") or _child_text(elem, "order"), default=0)
    existing = data.stop_assignments.get(ssp_ref)
    if existing is None or (quay_ref and not existing["quay_ref"]) or (
        bool(quay_ref) == bool(existing["quay_ref"]) and order < existing["order"]
    ):
        data.stop_assignments[ssp_ref] = {
            "quay_ref": quay_ref,
            "stop_place_ref": sp_ref,
            "order": order,
        }


def _parse_line(elem, data):
    line_id = (elem.get("id") or "").strip()
    if not line_id:
        return
    data.record_id_prefix(line_id)
    data.lines[line_id] = {
        "id": line_id,
        "public_code": _child_text(elem, "PublicCode"),
        "short_name": _child_text(elem, "ShortName"),
        "name": _child_text(elem, "Name"),
        "transport_mode": _child_text(elem, "TransportMode"),
        "transport_submode": _extract_submode(elem),
    }


def _parse_route(elem, data):
    route_id = (elem.get("id") or "").strip()
    if not route_id:
        return
    data.record_id_prefix(route_id)
    data.routes[route_id] = {
        "id": route_id,
        "name": _child_text(elem, "Name"),
        "line_ref": _child_ref(elem, "LineRef", "FlexibleLineRef"),
        "direction_type": _child_text(elem, "DirectionType"),
    }


def _parse_destination_display(elem, data):
    dd_id = (elem.get("id") or "").strip()
    if not dd_id:
        return
    front = _child_text(elem, "FrontText") or _child_text(elem, "SideText") or _child_text(elem, "Name")
    data.destination_displays[dd_id] = {
        "id": dd_id,
        "front_text": front,
        "name": _child_text(elem, "Name"),
    }


def _parse_journey_pattern(elem, data):
    jp_id = (elem.get("id") or "").strip()
    if not jp_id:
        return
    data.record_id_prefix(jp_id)
    route_ref = _child_ref(elem, "RouteRef")
    route_view = _child(elem, "RouteView")
    line_ref = _child_ref(route_view, "LineRef", "FlexibleLineRef") if route_view is not None else ""
    dd_ref = _child_ref(elem, "DestinationDisplayRef")
    points = []
    pis = _child(elem, "pointsInSequence")
    if pis is not None:
        for idx, ch in enumerate(pis):
            tag = local_name(ch.tag)
            if tag != "StopPointInJourneyPattern":
                continue
            spijp_id = (ch.get("id") or "").strip()
            order = _parse_int(ch.get("order"), default=idx + 1)
            ssp_ref = _child_ref(ch, "ScheduledStopPointRef")
            pt_dd_ref = _child_ref(ch, "DestinationDisplayRef")
            for_boarding = _parse_bool(_child_text(ch, "ForBoarding"), default=True)
            for_alighting = _parse_bool(_child_text(ch, "ForAlighting"), default=True)
            pt_info = {
                "id": spijp_id,
                "order": order,
                "ssp_ref": ssp_ref,
                "destination_display_ref": pt_dd_ref,
                "for_boarding": for_boarding,
                "for_alighting": for_alighting,
            }
            points.append(pt_info)
            if spijp_id:
                data.spijp_to_info[spijp_id] = pt_info
    points.sort(key=lambda item: item["order"])
    data.journey_patterns[jp_id] = {
        "id": jp_id,
        "route_ref": route_ref,
        "line_ref": line_ref,
        "destination_display_ref": dd_ref,
        "points": points,
    }


def _parse_vehicle_type(elem, data):
    vt_id = (elem.get("id") or "").strip()
    if not vt_id:
        return
    name = _child_text(elem, "Name") or _child_text(elem, "ShortName")
    capacity = None
    caps_container = _child(elem, "capacities")
    cap_elems = _children(caps_container, "PassengerCapacity") if caps_container is not None else []
    if not cap_elems:
        direct_cap = _child(elem, "PassengerCapacity")
        if direct_cap is not None:
            cap_elems = [direct_cap]
    for cap_elem in cap_elems:
        total = _parse_int(_child_text(cap_elem, "TotalCapacity"))
        if total is not None and total >= 0:
            capacity = total
            break
        parts = []
        for field in ("SeatingCapacity", "StandingCapacity", "PushchairCapacity", "WheelchairPlaceCapacity"):
            v = _parse_int(_child_text(cap_elem, field))
            if v is not None and v >= 0:
                parts.append(v)
        if parts:
            capacity = sum(parts)
            break
    data.vehicle_types[vt_id] = {
        "id": vt_id,
        "name": name,
        "capacity": "" if capacity is None else str(capacity),
    }


def _parse_block(elem, data):
    block_id = (elem.get("id") or "").strip()
    if not block_id:
        return
    journeys = _child(elem, "journeys")
    if journeys is not None:
        for ch in journeys:
            if local_name(ch.tag) in ("ServiceJourneyRef", "VehicleJourneyRef", "DatedServiceJourneyRef"):
                ref = (ch.get("ref") or "").strip()
                if ref:
                    data.journey_to_block[ref] = block_id


def _parse_day_type(elem, data):
    dt_id = (elem.get("id") or "").strip()
    if not dt_id:
        return
    weekdays = None
    props = _child(elem, "properties")
    if props is not None:
        for prop in _children(props, "PropertyOfDay"):
            dow_text = _child_text(prop, "DaysOfWeek")
            if dow_text:
                if weekdays is None:
                    weekdays = set()
                for token in dow_text.split():
                    weekdays.update(WEEKDAY_TOKENS.get(token.lower(), set()))
    data.day_types[dt_id] = {
        "id": dt_id,
        "days_of_week": weekdays,
    }


def _parse_operating_day(elem, data):
    od_id = (elem.get("id") or "").strip()
    if not od_id:
        return
    cal_date = _parse_iso_date(_child_text(elem, "CalendarDate"))
    if cal_date is not None:
        data.operating_days[od_id] = cal_date


def _parse_operating_period(elem, data):
    op_id = (elem.get("id") or "").strip()
    if not op_id:
        return
    from_date = _parse_iso_date(_child_text(elem, "FromDate"))
    to_date = _parse_iso_date(_child_text(elem, "ToDate"))
    bits = _child_text(elem, "ValidDayBits").replace(" ", "")
    data.operating_periods[op_id] = {
        "id": op_id,
        "from_date": from_date,
        "to_date": to_date,
        "valid_day_bits": bits or None,
    }


def _parse_day_type_assignment(elem, data):
    dt_ref = _child_ref(elem, "DayTypeRef")
    if not dt_ref:
        return
    order = _parse_int(elem.get("order"), default=0)
    date_val = _parse_iso_date(_child_text(elem, "Date"))
    od_ref = _child_ref(elem, "OperatingDayRef")
    op_ref = _child_ref(elem, "OperatingPeriodRef", "UicOperatingPeriodRef")
    is_avail_txt = _child_text(elem, "isAvailable") or _child_text(elem, "IsAvailable")
    is_available = _parse_bool(is_avail_txt, default=True)
    data.day_type_assignments.append({
        "order": order,
        "day_type_ref": dt_ref,
        "date": date_val,
        "operating_day_ref": od_ref,
        "operating_period_ref": op_ref,
        "is_available": is_available,
    })


def _parse_service_journey(elem, frame_inline_conds, frame_cond_refs, data):
    sj_id = (elem.get("id") or "").strip()
    if not sj_id:
        return
    data.record_id_prefix(sj_id)
    inline_conds, cond_refs = _collect_validity_conditions(elem, data)

    dt_refs = []
    for container_name in ("dayTypes", "DayTypeRefs"):
        container = _child(elem, container_name)
        if container is not None:
            for ch in _children(container, "DayTypeRef"):
                ref = (ch.get("ref") or "").strip()
                if ref and ref not in dt_refs:
                    dt_refs.append(ref)
    for ch in _children(elem, "DayTypeRef"):
        ref = (ch.get("ref") or "").strip()
        if ref and ref not in dt_refs:
            dt_refs.append(ref)

    passing_times = []
    pts_elem = _child(elem, "passingTimes")
    if pts_elem is not None:
        for pt in _children(pts_elem, "TimetabledPassingTime"):
            spijp_ref = _child_ref(pt, "StopPointInJourneyPatternRef", "PointInJourneyPatternRef")
            arr_txt = _child_text(pt, "ArrivalTime")
            dep_txt = _child_text(pt, "DepartureTime")
            arr_off = _parse_int(_child_text(pt, "ArrivalDayOffset"))
            dep_off = _parse_int(_child_text(pt, "DepartureDayOffset"))
            wait_sec = _parse_iso_duration(_child_text(pt, "WaitingTime"))
            passing_times.append({
                "spijp_ref": spijp_ref,
                "arrival_sec": _parse_clock_time(arr_txt),
                "departure_sec": _parse_clock_time(dep_txt),
                "arrival_day_offset": arr_off,
                "departure_day_offset": dep_off,
                "waiting_sec": wait_sec,
            })

    block_ref = _child_ref(elem, "BlockRef")
    if block_ref:
        data.journey_to_block[sj_id] = block_ref

    data.service_journeys.append({
        "id": sj_id,
        "name": _child_text(elem, "Name"),
        "line_ref": _child_ref(elem, "LineRef", "FlexibleLineRef"),
        "journey_pattern_ref": _child_ref(elem, "JourneyPatternRef", "ServiceJourneyPatternRef"),
        "transport_mode": _child_text(elem, "TransportMode"),
        "transport_submode": _extract_submode(elem),
        "vehicle_type_ref": _child_ref(elem, "VehicleTypeRef"),
        "block_ref": block_ref,
        "destination_display_ref": _child_ref(elem, "DestinationDisplayRef"),
        "day_type_refs": dt_refs,
        "inline_availability_conditions": inline_conds,
        "availability_condition_refs": cond_refs,
        "frame_inline_conditions": list(frame_inline_conds),
        "frame_condition_refs": list(frame_cond_refs),
        "passing_times": passing_times,
    })


def _parse_dated_service_journey(elem, data):
    dsj_id = (elem.get("id") or "").strip()
    sj_ref = _child_ref(elem, "ServiceJourneyRef", "serviceJourneyRef")
    od_ref = _child_ref(elem, "OperatingDayRef", "operatingDayRef")
    alteration = _child_text(elem, "ServiceAlteration")
    if not sj_ref or not od_ref:
        return
    entry = {
        "id": dsj_id or ("%s_%s" % (sj_ref, od_ref)),
        "service_journey_ref": sj_ref,
        "operating_day_ref": od_ref,
        "service_alteration": alteration,
    }
    data.dated_service_journeys.append(entry)
    data.dsj_by_sj[sj_ref].append(entry)


def _dispatch_entity(elem, default_srs, dialect, frame_inline_conds, frame_cond_refs, data):
    tag = local_name(elem.tag)
    if tag == "StopPlace":
        _parse_stop_place(elem, default_srs, dialect, data)
    elif tag == "Quay":
        _parse_quay(elem, default_srs, dialect, data)
    elif tag == "ScheduledStopPoint":
        _parse_scheduled_stop_point(elem, default_srs, dialect, data)
    elif tag == "PassengerStopAssignment":
        _parse_passenger_stop_assignment(elem, data)
    elif tag in ("Line", "FlexibleLine"):
        _parse_line(elem, data)
    elif tag == "Route":
        _parse_route(elem, data)
    elif tag == "DestinationDisplay":
        _parse_destination_display(elem, data)
    elif tag in ("JourneyPattern", "ServiceJourneyPattern"):
        _parse_journey_pattern(elem, data)
    elif tag == "VehicleType":
        _parse_vehicle_type(elem, data)
    elif tag == "Block":
        _parse_block(elem, data)
    elif tag == "DayType":
        _parse_day_type(elem, data)
    elif tag == "OperatingDay":
        _parse_operating_day(elem, data)
    elif tag in ("OperatingPeriod", "UicOperatingPeriod"):
        _parse_operating_period(elem, data)
    elif tag == "DayTypeAssignment":
        _parse_day_type_assignment(elem, data)
    elif tag == "AvailabilityCondition":
        parsed = _parse_availability_condition(elem)
        if parsed["id"]:
            data.availability_conditions[parsed["id"]] = parsed
    elif tag == "ServiceJourney":
        _parse_service_journey(elem, frame_inline_conds, frame_cond_refs, data)
    elif tag == "DatedServiceJourney":
        _parse_dated_service_journey(elem, data)
    elif tag == "ServiceCalendar":
        fd = _parse_iso_date(_child_text(elem, "FromDate"))
        td = _parse_iso_date(_child_text(elem, "ToDate"))
        if fd is not None or td is not None:
            data.service_calendars.append({"from_date": fd, "to_date": td})
        for sub_name in ("dayTypes", "operatingDays", "operatingPeriods", "dayTypeAssignments"):
            sub = _child(elem, sub_name)
            if sub is not None:
                for ch in sub:
                    _dispatch_entity(ch, default_srs, dialect, frame_inline_conds, frame_cond_refs, data)


def _walk_frame(frame_elem, inherited_srs, dialect, inherited_inline_conds, inherited_cond_refs, data):
    tag = local_name(frame_elem.tag)
    tof = _child_ref(frame_elem, "TypeOfFrameRef")
    if tof:
        data.type_of_frame_refs.append(tof)

    cur_srs = _parse_frame_defaults(frame_elem, inherited_srs, data)
    inline_conds, cond_refs = _collect_validity_conditions(frame_elem, data)
    cur_inline = inherited_inline_conds + inline_conds
    cur_refs = inherited_cond_refs + cond_refs

    codespaces = _child(frame_elem, "codespaces")
    if codespaces is not None:
        for cs in _children(codespaces, "Codespace"):
            xmlns_txt = _child_text(cs, "Xmlns") or _child_text(cs, "XmlnsUrl")
            if xmlns_txt:
                data.codespaces.append(xmlns_txt)

    if tag == "CompositeFrame":
        frames_elem = _child(frame_elem, "frames")
        if frames_elem is not None:
            for child_frame in frames_elem:
                _walk_frame(child_frame, cur_srs, dialect, cur_inline, cur_refs, data)
        return

    for ch in frame_elem:
        ch_tag = local_name(ch.tag)
        if ch_tag in (
            "stopPlaces", "quays", "scheduledStopPoints", "stopAssignments",
            "lines", "routes", "destinationDisplays", "journeyPatterns",
            "vehicleTypes", "blocks", "dayTypes", "operatingDays",
            "operatingPeriods", "dayTypeAssignments", "vehicleJourneys",
            "serviceJourneys", "datedServiceJourneys", "members",
        ):
            for item in ch:
                _dispatch_entity(item, cur_srs, dialect, cur_inline, cur_refs, data)
        elif ch_tag == "ServiceCalendar":
            _dispatch_entity(ch, cur_srs, dialect, cur_inline, cur_refs, data)
        elif ch_tag.endswith("Frame"):
            _walk_frame(ch, cur_srs, dialect, cur_inline, cur_refs, data)


def parse_netex_sources(sources, dialect=None):
    """Parse one or more NeTEx XML byte payloads into a unified NeTExData model."""
    data = NeTExData()
    parsed_roots = []
    for label, xml_bytes, _ in sources:
        try:
            root = ET.fromstring(xml_bytes)
        except ET.ParseError as exc:
            raise ValueError("'%s' is not a valid XML file (%s)." % (label, exc))
        root_tag = local_name(root.tag)
        if root_tag.lower() != "publicationdelivery":
            raise ValueError(
                "'%s' is not a NeTEx PublicationDelivery file (root element is '%s')." % (label, root_tag)
            )
        ver = (root.get("version") or "").strip()
        if ver:
            data.root_versions.append(ver)
        part = _child_text(root, "ParticipantRef")
        if part:
            data.participant_refs.append(part)
        parsed_roots.append(root)

    # First lightweight scan for dialect auto-detection before coordinate conversion
    effective_dialect = dialect
    if effective_dialect is None:
        probe = NeTExData()
        probe.root_versions = list(data.root_versions)
        probe.participant_refs = list(data.participant_refs)
        for root in parsed_roots:
            for elem in root.iter():
                et = local_name(elem.tag)
                if et == "TypeOfFrameRef" and elem.get("ref"):
                    probe.type_of_frame_refs.append(elem.get("ref"))
                elif et == "DefaultLocationSystem" and elem.text:
                    probe.default_location_systems.append(elem.text.strip())
                elif et == "DatedServiceJourney":
                    probe.dated_service_journeys.append({"id": elem.get("id") or ""})
                elif et in ("StopPlace", "ScheduledStopPoint", "Line", "ServiceJourney"):
                    probe.record_id_prefix(elem.get("id") or "")
        effective_dialect = detect_dialect(probe)

    for root in parsed_roots:
        data_objects = _child(root, "dataObjects")
        if data_objects is None:
            continue
        for ch in data_objects:
            ch_tag = local_name(ch.tag)
            if ch_tag.endswith("Frame"):
                _walk_frame(ch, "", effective_dialect, [], [], data)
            elif ch_tag in ("siteFrames", "serviceFrames", "serviceCalendarFrames",
                            "timetableFrames", "resourceFrames", "vehicleScheduleFrames"):
                for sub_frame in ch:
                    _walk_frame(sub_frame, "", effective_dialect, [], [], data)

    return data, effective_dialect


def _matches_valid_day_bits(target_date, from_date, to_date, bits):
    if bits:
        if from_date is None:
            return False
        idx = (target_date - from_date).days
        return 0 <= idx < len(bits) and bits[idx] == "1"
    if from_date is not None and target_date < from_date:
        return False
    if to_date is not None and target_date > to_date:
        return False
    return True


def _is_day_type_active(dt_id, target_date, data, assignments_by_dt):
    dt = data.day_types.get(dt_id, {})
    weekdays = dt.get("days_of_week")
    assignments = assignments_by_dt.get(dt_id, [])

    if assignments:
        # Evaluate OperatingPeriod assignments before explicit single-date/OperatingDay overrides
        ordered = sorted(
            assignments,
            key=lambda a: (1 if (a["date"] is not None or a["operating_day_ref"]) else 0, a["order"]),
        )
        active = False
        for asgn in ordered:
            matched = False
            if asgn["date"] is not None:
                matched = (asgn["date"] == target_date)
            elif asgn["operating_day_ref"]:
                od_date = data.operating_days.get(asgn["operating_day_ref"])
                matched = (od_date == target_date)
            elif asgn["operating_period_ref"]:
                op = data.operating_periods.get(asgn["operating_period_ref"])
                if op is not None:
                    if op["valid_day_bits"]:
                        matched = _matches_valid_day_bits(
                            target_date, op["from_date"], op["to_date"], op["valid_day_bits"]
                        )
                    else:
                        in_range = _matches_valid_day_bits(target_date, op["from_date"], op["to_date"], None)
                        if in_range:
                            matched = (weekdays is None) or (target_date.weekday() in weekdays)
            if matched:
                active = asgn["is_available"]
        return active

    if weekdays is not None:
        if target_date.weekday() not in weekdays:
            return False
        if data.service_calendars:
            return any(
                _matches_valid_day_bits(target_date, sc["from_date"], sc["to_date"], None)
                for sc in data.service_calendars
            )
        return True

    if data.day_type_assignments:
        return False
    return True


def _eval_availability_conditions(conds, target_date, data, assignments_by_dt):
    if not conds:
        return True
    positives = [c for c in conds if c["is_available"]]
    negatives = [c for c in conds if not c["is_available"]]

    def _cond_matches(cond):
        if not _matches_valid_day_bits(target_date, cond["from_date"], cond["to_date"], cond["valid_day_bits"]):
            return False
        if cond["day_type_refs"]:
            return any(_is_day_type_active(dt_id, target_date, data, assignments_by_dt)
                       for dt_id in cond["day_type_refs"])
        return True

    for neg in negatives:
        if _cond_matches(neg):
            return False
    if positives:
        return any(_cond_matches(pos) for pos in positives)
    return True


def _resolve_condition_list(inline_conds, cond_refs, data):
    resolved = list(inline_conds)
    for ref in cond_refs:
        cond = data.availability_conditions.get(ref)
        if cond is not None:
            resolved.append(cond)
    return resolved


def select_active_journeys(data, target_date, dialect):
    """Return list of (trip_id, service_journey_dict) active on target_date."""
    if target_date is None:
        return [(sj["id"], sj) for sj in data.service_journeys]

    profile = DIALECT_PROFILES.get(dialect, DIALECT_PROFILES["CEN"])
    assignments_by_dt = defaultdict(list)
    for asgn in data.day_type_assignments:
        assignments_by_dt[asgn["day_type_ref"]].append(asgn)

    active_instances = []
    for sj in data.service_journeys:
        frame_conds = _resolve_condition_list(sj["frame_inline_conditions"], sj["frame_condition_refs"], data)
        if frame_conds and not _eval_availability_conditions(frame_conds, target_date, data, assignments_by_dt):
            continue

        dsjs = data.dsj_by_sj.get(sj["id"], [])
        if dsjs:
            non_cancel = [
                d for d in dsjs
                if d["service_alteration"].lower() not in ("cancellation", "cancelled", "canceled")
            ]
            cancelled_on_date = any(
                d["service_alteration"].lower() in ("cancellation", "cancelled", "canceled")
                and data.operating_days.get(d["operating_day_ref"]) == target_date
                for d in dsjs
            )
            if non_cancel:
                matching = [
                    d for d in non_cancel
                    if data.operating_days.get(d["operating_day_ref"]) == target_date
                ]
                if not matching or cancelled_on_date:
                    continue
                if len(matching) == 1:
                    active_instances.append((sj["id"], sj))
                else:
                    for d in matching:
                        active_instances.append((d["id"], sj))
                continue
            if cancelled_on_date:
                continue

        sj_conds = _resolve_condition_list(
            sj["inline_availability_conditions"], sj["availability_condition_refs"], data
        )
        if sj_conds:
            if not _eval_availability_conditions(sj_conds, target_date, data, assignments_by_dt):
                continue
            if profile["prefer_availability_conditions"]:
                active_instances.append((sj["id"], sj))
                continue

        if sj["day_type_refs"]:
            if any(_is_day_type_active(dt_id, target_date, data, assignments_by_dt)
                   for dt_id in sj["day_type_refs"]):
                active_instances.append((sj["id"], sj))
            continue

        active_instances.append((sj["id"], sj))

    return active_instances


def _resolve_stop(ssp_ref, data):
    """Resolve a ScheduledStopPoint reference into (stop_id, stop_name, lon, lat, fare_zone, mode_hint)."""
    ssp = data.scheduled_stop_points.get(ssp_ref, {})
    asgn = data.stop_assignments.get(ssp_ref, {})
    quay_ref = asgn.get("quay_ref") or ssp.get("quay_ref") or ""
    sp_ref = asgn.get("stop_place_ref") or ssp.get("stop_place_ref") or ""

    quay = data.quays.get(quay_ref, {}) if quay_ref else {}
    if not sp_ref and quay.get("stop_place_id"):
        sp_ref = quay["stop_place_id"]
    sp = data.stop_places.get(sp_ref, {}) if sp_ref else {}

    lon = lat = None
    for candidate in (quay, ssp, sp):
        if candidate.get("lon") is not None and candidate.get("lat") is not None:
            lon, lat = candidate["lon"], candidate["lat"]
            break

    stop_id = quay.get("id") or ssp.get("id") or ssp_ref
    stop_name = ssp.get("name") or sp.get("name") or quay.get("name") or stop_id
    fare_zone = ssp.get("tariff_zone") or quay.get("tariff_zone") or sp.get("tariff_zone") or ""
    mode_hint = sp.get("transport_mode") or ""
    return stop_id, stop_name, lon, lat, fare_zone, mode_hint


def _extract_journey_stops(sj, jp, data):
    """Extract ordered stop rows with resolved arrival/departure times in seconds."""
    jp_points = jp["points"] if jp else []
    jp_by_id = {p["id"]: p for p in jp_points if p["id"]}

    raw_stops = []
    for idx, pt in enumerate(sj["passing_times"]):
        pt_info = None
        if pt["spijp_ref"]:
            pt_info = jp_by_id.get(pt["spijp_ref"]) or data.spijp_to_info.get(pt["spijp_ref"])
        elif idx < len(jp_points):
            pt_info = jp_points[idx]
        if pt_info is None:
            continue
        if not pt_info["for_boarding"] and not pt_info["for_alighting"]:
            continue

        ssp_ref = pt_info["ssp_ref"]
        if not ssp_ref:
            continue

        arr_sec = pt["arrival_sec"]
        dep_sec = pt["departure_sec"]
        arr_off = pt["arrival_day_offset"]
        dep_off = pt["departure_day_offset"]
        explicit_offset = (arr_off is not None) or (dep_off is not None)

        if arr_sec is not None:
            arr_sec += 86400 * (arr_off or 0)
        if dep_sec is not None:
            dep_sec += 86400 * (dep_off or 0)
        if arr_sec is None and dep_sec is not None:
            arr_sec = dep_sec
        elif dep_sec is None and arr_sec is not None:
            dep_sec = arr_sec + pt["waiting_sec"]

        raw_stops.append({
            "order": float(pt_info["order"]),
            "ssp_ref": ssp_ref,
            "dd_ref": pt_info["destination_display_ref"],
            "arrival_time": arr_sec,
            "departure_time": dep_sec,
            "explicit_offset": explicit_offset,
        })

    # Interpolate any untimed intermediate stops between timed stops
    timed_indices = [i for i, s in enumerate(raw_stops) if s["arrival_time"] is not None]
    if len(timed_indices) >= 2:
        for t_pos in range(len(timed_indices) - 1):
            i0 = timed_indices[t_pos]
            i1 = timed_indices[t_pos + 1]
            if i1 - i0 <= 1:
                continue
            t0 = raw_stops[i0]["departure_time"]
            t1 = raw_stops[i1]["arrival_time"]
            if t1 < t0:
                t1 += 86400
            span = i1 - i0
            for k in range(i0 + 1, i1):
                interp = int(round(t0 + (t1 - t0) * float(k - i0) / span))
                raw_stops[k]["arrival_time"] = interp
                raw_stops[k]["departure_time"] = interp

    # Drop any leading/trailing untimed points and resolve midnight rollover
    stops = [s for s in raw_stops if s["arrival_time"] is not None and s["departure_time"] is not None]
    prev_dep = None
    for s in stops:
        if not s["explicit_offset"]:
            if s["departure_time"] < s["arrival_time"]:
                s["departure_time"] += 86400
            while prev_dep is not None and s["arrival_time"] < prev_dep:
                s["arrival_time"] += 86400
                s["departure_time"] += 86400
        prev_dep = s["departure_time"]
    return stops


def _apply_time_window(rows, begin, end):
    """Apply GTFS-compatible midnight wrapping and begin/end time window filtering."""
    if not rows:
        return rows

    by_trip = defaultdict(list)
    for row in rows:
        by_trip[row["trip_id"]].append(row)

    normalized = []
    for trip_id, trip_rows in by_trip.items():
        trip_rows.sort(key=lambda r: r["stop_sequence"])
        if trip_rows[0]["arrival_time"] >= 86400:
            for r in trip_rows:
                r["arrival_time"] %= 86400
                r["departure_time"] %= 86400
        normalized.extend(trip_rows)

        trimmed = []
        for r in trip_rows:
            if r["arrival_time"] > 86400:
                copy_r = dict(r)
                copy_r["trip_id"] = trip_id + ".trimmed"
                copy_r["block_id"] = ""
                copy_r["arrival_time"] = r["arrival_time"] % 86400
                copy_r["departure_time"] = r["departure_time"] % 86400
                trimmed.append(copy_r)
        normalized.extend(trimmed)

    time_interval = end - begin
    if time_interval < 86400 and end <= 86400:
        return [r for r in normalized if begin <= r["departure_time"] <= end]
    if time_interval < 86400 and end > 86400:
        wrap_end = end - 86400
        return [r for r in normalized if not (wrap_end < r["departure_time"] < begin)]
    return normalized


def get_merged_netex_data(options):
    """Load NeTEx input(s) into the canonical merged DataFrame expected by gtfs2pt."""
    sources = iter_netex_sources(options.netex)
    validate_netex_sources(
        sources,
        schema=getattr(options, "schema", None),
        no_validate=getattr(options, "noValidate", False),
        verbose=options.verbose,
    )

    requested_dialect = getattr(options, "netexDialect", None)
    data, effective_dialect = parse_netex_sources(sources, dialect=requested_dialect)
    if options.verbose:
        print("Loaded %d NeTEx XML source(s) using dialect '%s' (%s)." % (
            len(sources), effective_dialect, DIALECT_PROFILES[effective_dialect]["description"]))

    target_date = parse_target_date(options.date) if options.date else None
    active_journeys = select_active_journeys(data, target_date, effective_dialect)
    if not active_journeys:
        if options.date:
            print("Warning! No NeTEx journeys found for the given date %s." % options.date, file=sys.stderr)
        else:
            print("Warning! No NeTEx ServiceJourney elements found in input.", file=sys.stderr)
        return pd.DataFrame()

    split_modes = set(options.modes.split(","))
    rows = []
    missing_coords_stops = set()

    for trip_raw_id, sj in active_journeys:
        jp = data.journey_patterns.get(sj["journey_pattern_ref"])
        route = data.routes.get(jp["route_ref"]) if jp and jp.get("route_ref") else None
        line_ref = (
            sj["line_ref"]
            or (route["line_ref"] if route else "")
            or (jp.get("line_ref", "") if jp else "")
        )
        line = data.lines.get(line_ref, {})

        stops = _extract_journey_stops(sj, jp, data)
        if not stops:
            continue

        mode_hint = ""
        resolved_stops = []
        for s in stops:
            stop_id, stop_name, lon, lat, fare_zone, stop_mode = _resolve_stop(s["ssp_ref"], data)
            if not mode_hint and stop_mode:
                mode_hint = stop_mode
            if lon is None or lat is None:
                missing_coords_stops.add(stop_id)
                continue
            resolved_stops.append((s, stop_id, stop_name, lon, lat, fare_zone))

        if not resolved_stops:
            continue

        transport_mode = sj["transport_mode"] or line.get("transport_mode") or mode_hint
        transport_submode = sj["transport_submode"] or line.get("transport_submode") or ""
        route_type = resolve_route_type(transport_mode, transport_submode)
        osm_mode = GTFS2OSM_MODES.get(route_type, "bus")
        if osm_mode not in split_modes:
            continue

        route_raw = line_ref or (route["id"] if route else sj["journey_pattern_ref"]) or trip_raw_id
        route_id = gtfsutils.sanitize_id(route_raw)
        route_short_name = (
            line.get("public_code")
            or line.get("short_name")
            or line.get("name")
            or route_id
        )

        dd_ref = (
            sj["destination_display_ref"]
            or (jp["destination_display_ref"] if jp else "")
            or resolved_stops[0][0]["dd_ref"]
        )
        headsign = ""
        if dd_ref and dd_ref in data.destination_displays:
            headsign = data.destination_displays[dd_ref]["front_text"]
        elif route and route.get("name"):
            headsign = route["name"]
        elif sj["name"]:
            headsign = sj["name"]

        trip_id = gtfsutils.sanitize_id(trip_raw_id)
        block_raw = (
            sj["block_ref"]
            or data.journey_to_block.get(sj["id"], "")
            or data.journey_to_block.get(trip_raw_id, "")
        )
        block_id = gtfsutils.sanitize_id(block_raw) if block_raw else ""

        vt_ref = sj["vehicle_type_ref"]
        vt = data.vehicle_types.get(vt_ref, {}) if vt_ref else {}
        vt_id = gtfsutils.sanitize_id(vt_ref) if vt_ref else ""
        vt_name = vt.get("name", "")
        vt_cap = vt.get("capacity", "")

        for seq_idx, (s, stop_id, stop_name, lon, lat, fare_zone) in enumerate(resolved_stops, start=1):
            rows.append({
                "trip_id": trip_id,
                "block_id": block_id,
                "route_id": route_id,
                "route_short_name": str(route_short_name),
                "route_type": route_type,
                "stop_id": gtfsutils.sanitize_id(stop_id),
                "stop_name": str(stop_name),
                "stop_lat": float(lat),
                "stop_lon": float(lon),
                "stop_sequence": float(seq_idx),
                "fare_zone": str(fare_zone),
                "fare_token": "",
                "start_char": "",
                "trip_headsign": str(headsign),
                "arrival_time": int(s["arrival_time"]),
                "departure_time": int(s["departure_time"]),
                "vehicle_category_id": vt_id,
                "vehicle_category_name": vt_name,
                "person_capacity": vt_cap,
            })

    if missing_coords_stops and options.verbose:
        print("Warning: Skipped %d stop(s) without coordinates: %s" % (
            len(missing_coords_stops), ", ".join(sorted(missing_coords_stops)[:5])), file=sys.stderr)

    rows = _apply_time_window(rows, options.begin, options.end)
    if options.bbox:
        w, s_lat, e, n_lat = options.bbox
        rows = [
            r for r in rows
            if s_lat <= r["stop_lat"] <= n_lat and w <= r["stop_lon"] <= e
        ]

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    gtfsutils.normalize_vehicle_categories_df(df)
    cols = [
        "trip_id", "block_id", "route_id", "route_short_name", "route_type",
        "stop_id", "stop_name", "stop_lat", "stop_lon", "stop_sequence",
        "fare_zone", "fare_token", "start_char", "trip_headsign",
        "arrival_time", "departure_time",
    ]
    if not (df["block_id"] != "").any():
        cols.remove("block_id")
        options.joinBlocks = False
    for opt_col in ("vehicle_category_id", "vehicle_category_name", "person_capacity"):
        if opt_col in df.columns and (df[opt_col] != "").any():
            cols.append(opt_col)
    return df[cols]


def load_netex(options):
    full_data_merged = get_merged_netex_data(options)
    return gtfsutils.finalize_merged_data(options, full_data_merged)
