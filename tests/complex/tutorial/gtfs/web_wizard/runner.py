#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2011-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import gzip
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile
import xml.etree.ElementTree as ET

root = Path(os.environ["SUMO_HOME"])
sys.path.insert(0, str(root / "tools"))
import osmWebWizard  # noqa
import sumolib  # noqa

fixtures = root / "tests" / "tools" / "import" / "GTFS"
bbox = [10.509219, 52.256458, 10.530758, 52.270119]
catalog = (
    b"id,data_type,provider,status,urls.authentication_type,urls.latest,"
    b"location.bounding_box.minimum_longitude,location.bounding_box.minimum_latitude,"
    b"location.bounding_box.maximum_longitude,location.bounding_box.maximum_latitude\n"
    b"mdb-test,gtfs,Test Schedule,active,0,https://files.mobilitydatabase.org/mdb-test/latest.zip,10.4,52,10.6,53\n"
)
data = {
    "coords": bbox, "begin": 28800, "duration": 43200, "publicTransport": True,
    "ptModes": {"bus": True}, "vehicles": {}, "gtfsFeed": "mdb-test", "gtfsDate": "2020-11-11",
}


def use_map_fixture(args):
    with gzip.open(builder.files["osm"], "wb") as output:
        output.write(b'<osm version="0.6"/>')


def use_network_fixture(args):
    with (fixtures / "net.net.xml").open("rb") as original, gzip.open(builder.files["net"], "wb") as output:
        shutil.copyfileobj(original, output)
    stops = fixtures / "import_bus_routes" / "gtfs2pt_fcd" / "gtfs_additional.tools"
    shutil.copyfile(stops, builder.files["osmStops"])


def run_quietly(args, **options):
    result = subprocess.run(args, capture_output=True, text=True, **options)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.returncode


with patch("builtins.print"):
    builder = osmWebWizard.Builder(data, False)
try:
    offline_archive = SimpleNamespace(open=lambda url, timeout: (fixtures / "gtfs.zip").open("rb"))
    with patch.object(osmWebWizard, "urlopen", side_effect=lambda url, timeout: BytesIO(catalog)), \
            patch.object(osmWebWizard, "build_opener", return_value=offline_archive), \
            patch.object(osmWebWizard.osmGet, "get", use_map_fixture), \
            patch.object(osmWebWizard.osmBuild, "build", use_network_fixture), \
            patch.object(osmWebWizard.subprocess, "call", run_quietly), \
            patch.object(osmWebWizard.subprocess, "check_call", run_quietly), \
            patch("builtins.print"):
        builder.build()
        builder.makeConfigFile()
        builder.createBatch()
        builder.createZip()
    scheduled = ET.parse(builder.files["ptroutes"])
    vehicles = scheduled.findall("vehicle")
    end = data["begin"] + data["duration"]
    assert vehicles and all(data["begin"] <= float(v.get("depart")) <= end for v in vehicles)
    config = ET.parse(builder.files["config"])
    assert float(config.find(".//begin").get("value")) == data["begin"]
    assert float(config.find(".//end").get("value")) == end
    with ZipFile(builder.files["zip"]) as package:
        names = {Path(path).name for path in package.namelist()}
        for option in ("additional-files", "route-files"):
            assert set(config.find(".//" + option).get("value").split(",")) <= names
    run_quietly([sumolib.checkBinary("sumo"), "-c", builder.files_relative["config"],
                 "--end", str(data["begin"] + 1), "--route-steps", "0", "--ignore-route-errors", "false"],
                cwd=builder.tmp)
finally:
    builder.finalize()

print("Loaded the selected GTFS schedule, routes and stops in SUMO.")
