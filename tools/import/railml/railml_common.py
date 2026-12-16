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
import pathlib
import re
import sys
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr
import sumolib

XSI_LOCATION = "{http://www.w3.org/2001/XMLSchema-instance}schemaLocation"
MAX_SCHEMA_ERRORS = 5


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


def _schemaLocations(infile):
    """returns the list of (namespace, location) pairs of the xsi:schemaLocation of the root element,
       relative locations are resolved against the directory of the input file"""
    with sumolib.openz(infile, "rb") as f:
        for _, elem in ET.iterparse(f, events=("start",)):
            parts = elem.get(XSI_LOCATION, "").split()
            return [(parts[i], parts[i + 1] if re.match(r"^https?://", parts[i + 1]) else
                     os.path.join(os.path.dirname(infile), parts[i + 1])) for i in range(0, len(parts) - 1, 2)]
    return []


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


def _loadSchema(locations):
    """compiles a schema for all given (namespace, location) pairs, remote schemas are only downloaded to a
       temporary directory and not kept. Returns the schema and the namespaces whose schema could not be loaded."""
    from lxml import etree
    if locations[0][0] is None:
        # explicitly given schema
        return etree.XMLSchema(etree.parse(locations[0][1])), []
    imports = []
    unknown = []
    with tempfile.TemporaryDirectory() as tmpDir:
        done = set()
        for ns, location in locations:
            try:
                path = _fetch(location, tmpDir, done) if re.match(r"^https?://", location) else os.path.abspath(location)
                if not os.path.exists(path):
                    raise OSError("%s does not exist" % path)
            except OSError:
                # extension schemas are often unavailable, their elements cannot be checked
                unknown.append(ns)
                continue
            imports.append('<xs:import namespace=%s schemaLocation=%s/>' % (
                quoteattr(ns), quoteattr(pathlib.Path(path).as_uri())))
        wrapper = os.path.join(tmpDir, "wrapper.xsd")
        with open(wrapper, "w", encoding="utf-8") as f:
            f.write('<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">%s</xs:schema>' % "".join(imports))
        return etree.XMLSchema(etree.parse(wrapper)), unknown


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
            locations = [(None, options.schema)] if options.schema else _schemaLocations(infile)
            if not locations:
                if options.verbose:
                    print("Skipping schema validation of '%s' because it does not name a schema." % infile)
                continue
            key = tuple(locations)
            if key not in schemas:
                schemas[key] = _loadSchema(locations)
            schema, unknown = schemas[key]
            with sumolib.openz(infile, "rb") as f:
                doc = etree.parse(f)
            rootNS = etree.QName(doc.getroot()).namespace
            if not options.schema and (rootNS is None or rootNS in unknown or
                                       rootNS not in [ns for ns, _ in locations]):
                if options.verbose:
                    print("Skipping schema validation of '%s' because no schema is available for its namespace." % infile)
                continue
            valid = schema.validate(doc)
        except (OSError, ValueError, etree.LxmlError) as e:
            if options.verbose:
                print("Skipping schema validation of '%s' (%s)." % (infile, e))
            continue
        if not valid:
            errors = [e for e in schema.error_log if not any("{%s}" % ns in e.message for ns in unknown)]
            if not errors:
                continue
            print("Warning: '%s' does not conform to the schema (%s error(s), use --no-validate to disable "
                  "validation):" % (infile, len(errors)), file=sys.stderr)
            for e in errors[:MAX_SCHEMA_ERRORS]:
                print("  line %s: %s" % (e.line, e.message), file=sys.stderr)
            if len(errors) > MAX_SCHEMA_ERRORS:
                print("  ... and %s more" % (len(errors) - MAX_SCHEMA_ERRORS), file=sys.stderr)
