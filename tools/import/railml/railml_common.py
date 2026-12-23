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

# @file    railml_common.py
# @author  Michael Behrisch
# @date    2026-12-10

"""helper functions shared by the railML importers"""

import os
import re
import sys
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
import sumolib

XSI_LOCATION = "{http://www.w3.org/2001/XMLSchema-instance}schemaLocation"
MAX_SCHEMA_ERRORS = 5


def parseOperatingPeriods(infiles, includeUndated=False):
    """yield operating periods with their start and end dates resolved"""
    timeTable = {}
    for infile in infiles:
        for ttp in sumolib.xml.parse(infile, 'timetablePeriod', ignoreXmlns=True):
            timeTable[ttp.id] = (datetime.strptime(ttp.startDate[:10], "%Y-%m-%d") if ttp.startDate else None,
                                 datetime.strptime(ttp.endDate[:10], "%Y-%m-%d") if ttp.endDate else None)
    for infile in infiles:
        for op in sumolib.xml.parse(infile, 'operatingPeriod', ignoreXmlns=True):
            ttp = timeTable.get(op.timetablePeriodRef)
            op.startDate = (datetime.strptime(op.startDate[:10], "%Y-%m-%d") if op.startDate
                            else (ttp[0] if ttp else None))
            op.endDate = (datetime.strptime(op.endDate[:10], "%Y-%m-%d") if op.endDate
                          else (ttp[1] if ttp and ttp[1] else op.startDate))
            op.origin = ttp[0] if ttp and ttp[0] else op.startDate
            if op.startDate is not None or includeUndated:
                yield op


def localName(tag):
    return tag.split('}')[-1]


def comment(text):
    """returns text that can safely be put into an XML comment"""
    return re.sub(r"-(?=-)", "- ", str(text)).rstrip("-")


def checkInput(infiles, required):
    """Checks that all files are railML 2.x files and that every element name in required occurs in at least
       one of them. Returns an error message or None if the input is fine."""
    found = set()
    for infile in infiles:
        try:
            with sumolib.openz(infile, "rb") as f:
                result = _scan(f, infile, required, found)
            if result:
                return result
        except (ET.ParseError, UnicodeDecodeError):
            return "'%s' is not a valid XML file." % infile
        except OSError as e:
            return "'%s' cannot be read (%s)." % (infile, e.strerror)
    missing = sorted(required - found)
    if missing:
        return "Missing required railML element(s): %s." % ", ".join(missing)
    return None


def _scan(f, infile, required, found):
    isRoot = True
    for _, elem in ET.iterparse(f, events=("start",)):
        name = localName(elem.tag)
        if isRoot:
            isRoot = False
            if name.lower() != "railml":
                return "'%s' is not a railML file (root element is '%s')." % (infile, name)
            version = elem.get("version")
            if version is None:
                # the version attribute is optional in railML 2, railML 3 files are recognized by namespace
                version = "3" if "/3." in elem.tag.partition("}")[0] else "2"
            if version.split('.')[0] != "2":
                return "'%s' uses railML version %s. Only railML 2.x is supported." % (infile, version)
        found.add(name)
        if required <= found:
            break
    return None


def addCommonOptions(op):
    # added after combining parsers because positional arguments cannot be merged by conflict_handler="resolve"
    op.add_argument("infile", nargs="+", category="input", type=op.file_list,
                    help="define the input data file (mandatory)")
    op.add_argument("-w", "--waypoints", action="store_true", dest="waypoints", default=False,
                    help="write trainStops for block posts and other control points that can be used as "
                    "waypoints by the timetable import (infrastructure) and write waypoints in addition to "
                    "stops (timetable)")
    op.add_argument("-v", "--verbose", action="store_true", dest="verbose", default=False,
                    help="tell me what you are doing")
    op.add_argument("--schema", category="input", dest="schema", metavar="FILE",
                    help="validate the input against this XML schema instead of the one the input file refers to "
                    "in xsi:schemaLocation")
    op.add_argument("--no-validate", action="store_true", dest="noValidate", default=False,
                    help="do not validate the input against the railML schema")


def _railmlSchemaLocation(infile):
    """returns the schema location declared for the namespace of the root element (or None)"""
    with sumolib.openz(infile, "rb") as f:
        for _, elem in ET.iterparse(f, events=("start",)):
            ns = elem.tag.partition("}")[0].lstrip("{") if "}" in elem.tag else None
            parts = elem.get(XSI_LOCATION, "").split()
            return next((parts[i + 1] for i in range(0, len(parts) - 1, 2) if parts[i] == ns), None)


def _fetch(url, targetDir, done):
    """fetch a schema and everything it includes or imports, returns the path of the local copy of the schema"""
    path = os.path.join(targetDir, os.path.basename(urllib.parse.urlparse(url).path))
    if path in done:
        return path
    done.add(path)
    request = urllib.request.Request(url, headers={"User-Agent": "sumo-railml-import"})
    with urllib.request.urlopen(request, timeout=30) as response:
        content = response.read().decode("utf-8")
    pending = []

    def localize(match):
        absolute = urllib.parse.urljoin(url, match.group(2))
        pending.append(absolute)
        return match.group(1) + os.path.basename(urllib.parse.urlparse(absolute).path) + match.group(3)

    content = re.sub(r'(schemaLocation\s*=\s*")([^"]+)(")', localize, content)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    for dependency in pending:
        _fetch(dependency, targetDir, done)
    return path


def _loadSchema(location):
    """compiles the schema, remote schemas are only downloaded to a temporary directory and not kept"""
    from lxml import etree
    if re.match(r"^https?://", location):
        with tempfile.TemporaryDirectory() as tmpDir:
            return etree.XMLSchema(etree.parse(_fetch(location, tmpDir, set())))
    return etree.XMLSchema(etree.parse(location))


def validateInput(options):
    """Validates the input files against the railML schema and issues warnings if they do not conform. The schema is
       taken from --schema or from xsi:schemaLocation. Does nothing if validation is disabled, no schema is known or
       lxml is not available. Problems with the schema itself are only reported in verbose mode."""
    if options.noValidate:
        return
    try:
        from lxml import etree
    except ImportError:
        if options.verbose:
            print("Skipping schema validation because lxml is not installed.")
        return
    schemas = {}
    for infile in options.infile:
        try:
            location = options.schema or _railmlSchemaLocation(infile)
            if location is None:
                if options.verbose:
                    print("Skipping schema validation of '%s' because it does not name a schema." % infile)
                continue
            if location not in schemas:
                schemas[location] = _loadSchema(location)
            schema = schemas[location]
            with sumolib.openz(infile, "rb") as f:
                valid = schema.validate(etree.parse(f))
        except (OSError, ValueError, etree.LxmlError) as e:
            if options.verbose:
                print("Skipping schema validation of '%s' (%s)." % (infile, e))
            continue
        if not valid:
            errors = list(schema.error_log)
            print("Warning: '%s' does not conform to the schema (%s error(s), use --no-validate to disable "
                  "validation):" % (infile, len(errors)), file=sys.stderr)
            for e in errors[:MAX_SCHEMA_ERRORS]:
                print("  line %s: %s" % (e.line, e.message), file=sys.stderr)
            if len(errors) > MAX_SCHEMA_ERRORS:
                print("  ... and %s more" % (len(errors) - MAX_SCHEMA_ERRORS), file=sys.stderr)
