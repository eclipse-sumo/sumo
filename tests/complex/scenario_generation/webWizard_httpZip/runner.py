#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2014-2026 German Aerospace Center (DLR) and others.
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
# @date    2026-12-13

import base64
import contextlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
import time
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, os.path.join(os.environ["SUMO_HOME"], "tools"))
import osmWebWizard  # noqa
import sumolib  # noqa


class MapHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        data = Path("osm.xml").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/xml")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@contextlib.contextmanager
def serve(handler):
    with HTTPServer(("127.0.0.1", 0), handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield server, "http://127.0.0.1:%s" % server.server_port
        finally:
            server.shutdown()
            worker.join()


def request_zip(address, options):
    request = Request(address + "/build", data=json.dumps(options).encode("utf-8"),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=10) as response:
        assert json.load(response) == {"status": "started"}
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        with urlopen(address + "/progress", timeout=10) as response:
            message = json.load(response)["data"]
        if message.startswith("zip "):
            return ZipFile(io.BytesIO(base64.b64decode(message[4:], validate=True)))
        time.sleep(0.05)
    raise AssertionError("The HTTP progress endpoint did not return a ZIP")


def check_scenario(address, map_url, output, vehicles):
    options = {"coords": [13, 52, 13.02, 52.02], "osmMirror": map_url,
               "roadTypes": {"Highway": ["residential"]}, "vehicles": vehicles,
               "duration": 600}
    with request_zip(address, options) as archive:
        expected = {"osm.net.xml.gz", "osm.view.xml", "osm.sumocfg", "osm.wizardcfg", "run.bat"}
        if vehicles:
            expected.update(("build.bat", "osm.passenger.trips.xml", "output.add.xml"))
        assert len(archive.namelist()) == len(expected) and set(archive.namelist()) == expected
        archive.extractall(output)
    if vehicles:
        assert ET.parse(output / "osm.passenger.trips.xml").find("trip") is not None
    run = subprocess.run([sumolib.checkBinary("sumo"), "-c", "osm.sumocfg", "--end", "2"],
                         cwd=output, capture_output=True, text=True, timeout=20)
    assert run.returncode == 0, run.stderr
    print("Remote archive with%s passenger demand loads from its extracted root." % ("" if vehicles else "out"))


with tempfile.TemporaryDirectory(dir=os.getcwd()) as temp_folder:
    tempfile.tempdir = temp_folder
    with serve(MapHandler) as (_, map_url):
        with serve(osmWebWizard.OSMImporterHTTPHandler) as (server, wizard_url):
            server.local = False
            server.output = None
            server.messages = []
            check_scenario(wizard_url, map_url, Path(temp_folder) / "empty", {})
            check_scenario(wizard_url, map_url, Path(temp_folder) / "demand",
                           {"passenger": {"count": 12, "fringeFactor": 2}})
