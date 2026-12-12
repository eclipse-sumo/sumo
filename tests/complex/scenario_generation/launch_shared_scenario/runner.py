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

# @file    runner.py

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import sys
from threading import Thread
from unittest.mock import patch
from urllib.request import urlopen
from zipfile import ZipFile

sumo_home = Path(os.environ["SUMO_HOME"])
sys.path.append(str(sumo_home / "tools"))

from runScenario import main  # noqa


class QuietFileServer(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def launch(source, destination, expected):
    assert main([source, "--headless", "--output-directory", destination]) == 0
    summary, = Path(destination).rglob("summary.xml")
    assert summary.parent.name == expected, summary
    print("Selected %s" % expected)


network = sumo_home / "tests/tools/route/tracemapper/three_split.net.xml"
config = """<configuration>
    <input><net-file value="net.net.xml"/></input>
    <output><summary-output value="summary.xml"/></output>
    <time><end value="1"/></time>
    <report><no-step-log value="true"/><duration-log.disable value="true"/></report>
</configuration>
"""
with ZipFile("scenario.zip", "w") as archive:
    for name in ("a_default", "examples/scenario"):
        archive.writestr("repo-commit/%s/run.sumocfg" % name, config)
        archive.write(network, "repo-commit/%s/net.net.xml" % name)

with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietFileServer, directory=os.getcwd())) as server:
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    archive_url = "http://127.0.0.1:%s/scenario.zip" % server.server_port
    try:
        launch(archive_url, "remote_archive", "a_default")
        with patch("runScenario.urlopen", side_effect=lambda url, **kw: urlopen(archive_url, **kw)) as download:
            launch("https://github.com/owner/repo", "github_repository", "a_default")
            download.assert_called_once_with("https://api.github.com/repos/owner/repo/zipball", timeout=60)
            download.reset_mock()
            launch("https://github.com/owner/repo/tree/refs%2Ftest/examples", "github_subdirectory", "scenario")
            download.assert_called_once_with("https://api.github.com/repos/owner/repo/zipball/refs%2Ftest", timeout=60)
    finally:
        server.shutdown()
        worker.join()
