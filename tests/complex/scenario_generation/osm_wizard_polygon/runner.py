#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys
from io import BytesIO
from unittest.mock import patch
from xml.etree import ElementTree

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import osmGet
import osmWebWizard

polygon = "13,52 13.02,52 13.01,52.01 13.02,52.02 13,52.02"
data = osmWebWizard.options_to_data(osmWebWizard.get_options(["--selection-polygon", polygon]))
with open("selected.wizardcfg", "w") as config:
    config.write(osmWebWizard.get_options(osmWebWizard.data_to_args(data)).config_as_string)
replayed = osmWebWizard.options_to_data(osmWebWizard.get_options(["-c", "selected.wizardcfg"]))
assert replayed["selectionPolygon"] == polygon


def response(request, **kwargs):
    query = ElementTree.fromstring(request.data)
    bounds = {p.get("bounds") for p in query.iter("polygon-query")}
    assert len(bounds) == 1
    print("Polygon coordinates (lat lon):", next(iter(bounds)))
    tile = query.find(".//bbox-query")
    print("Tile longitude range:", tile.get("w"), tile.get("e"))
    for tag in query.findall(".//query[has-kv]"):
        assert tag.find("polygon-query") is not None
        assert tag.find("bbox-query") is not None
    stream = BytesIO(b'<?xml version="1.0"?><osm version="0.6"/>')
    stream.getheader = lambda name: None
    return stream


with patch.object(osmGet, "urlopen", response):
    osmGet.get(["--selection-polygon", polygon, "--url", "https://example.org",
                "--tiles", "2", "--shapes", "--road-types", '{"highway":["residential"]}'])
