#!/usr/bin/env python3
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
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
# @date    2026-12-13

from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

API = "https://api.github.com/repos/DLR-TS/SUMOLibraries/releases"
SCRIPT = Path(os.environ["SUMO_HOME"]) / "tools/devel/download_sumolibraries.py"
ARCHIVES = {}


def release(tag, name, draft=False):
    with BytesIO() as archive:
        with ZipFile(archive, "w") as bundle:
            bundle.writestr("downloaded-release.txt", tag)
        data = archive.getvalue()
    url = API + "/assets/" + tag
    ARCHIVES[url] = data
    return {"tag_name": tag, "draft": draft, "assets": [{"name": name, "url": url, "size": len(data)}]}


def check(description, arguments, pages, expected_tag):
    def response(request):
        url = request.full_url
        if url in ARCHIVES:
            assert request.get_header("Accept") == "application/octet-stream"
            return BytesIO(ARCHIVES[url])
        payload, link = pages[url]
        result = BytesIO(json.dumps(payload).encode("ascii"))
        result.headers = {"Link": link}
        return result

    with patch("urllib.request.urlopen", response), patch.object(sys, "argv", [str(SCRIPT), *arguments]):
        with redirect_stdout(StringIO()) as output:
            runpy.run_path(str(SCRIPT), run_name="__main__")
    assert output.getvalue().splitlines()[0] == "Release " + expected_tag, output.getvalue()
    assert Path("downloaded-release.txt").read_text(encoding="utf-8") == expected_tag
    print(description, expected_tag)


stable = release("1.30.0.dev", "SUMOLibraries-1.30.0.dev.zip")
dependency = release("deps-jupedsim-1.4.3-80a18d30", "jupedsim-1.4.3.zip")
draft = release("draft", "SUMOLibraries-draft.zip", draft=True)
check("Stable lookup downloaded", [], {API + "/latest": (stable, "")}, stable["tag_name"])
check("Explicit tag downloaded", ["--prerelease", dependency["tag_name"]],
      {API + "/tags/" + dependency["tag_name"]: (dependency, "")}, dependency["tag_name"])
check("Prerelease lookup downloaded", ["--prerelease"],
      {API: ([draft, dependency], '<' + API + '?page=2>; rel="next"'),
       API + "?page=2": ([stable], "")}, stable["tag_name"])
