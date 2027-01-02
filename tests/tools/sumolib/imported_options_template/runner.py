#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2016-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-04

from io import StringIO
import os
import sys
from xml.etree import ElementTree
from xml.sax import parse

sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'tools'))
from sumolib.options import ArgumentParser, ConfigurationReader  # noqa


parser = ArgumentParser()
parse("input_config.xml", ConfigurationReader(parser, None, None))
options = parser.parse_args(["--reverse", "--offset", "1.5"])
assert options.reverse and options.offset == 1.5
with StringIO() as output:
    parser.write_config_to_file(output, options, print_template=True)
    template = ElementTree.fromstring(output.getvalue())

for name, category, kind in (("net-file", "input", "string"), ("reverse", "processing", "bool"),
                             ("offset", "processing", "float")):
    element = template.find(name)
    assert element is not None
    assert element.get("category") == category
    assert element.get("type") == kind
    assert "positional" not in element.attrib and "required" not in element.attrib
    print(name, category, kind)
